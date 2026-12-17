import json
import logging
from datetime import UTC, datetime
from hashlib import sha256

from app.core.config import settings
from app.core.exceptions import AppException
from app.repositories import assessment_repository, dish_repository, meal_repository
from app.repositories import vision_feedback_repository as feedback_repository
from app.services import (
    consent_service,
    nutrition_service,
    region_learning,
    vietfood,
    vision_feedback,
    vision_service,
)
from app.services.ownership import member

logger = logging.getLogger("uvicorn.error").getChild("vision")

MAGIC = {
    "image/jpeg": lambda b: b.startswith(b"\xff\xd8\xff"),
    "image/png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda b: b.startswith(b"RIFF") and b[8:12] == b"WEBP",
}


async def validate_images(files):
    if not 1 <= len(files) <= 5:
        raise AppException("VALIDATION_ERROR", "Provide 1 to 5 images", 422)
    result = []
    for file in files:
        mime = file.content_type
        if mime not in MAGIC:
            raise AppException(
                "UNSUPPORTED_MEDIA_TYPE", "JPEG, PNG or WebP required", 415
            )
        content = await file.read(8 * 1024 * 1024 + 1)
        if len(content) > 8 * 1024 * 1024:
            raise AppException("FILE_TOO_LARGE", "Each image must be at most 8 MB", 413)
        if not MAGIC[mime](content):
            raise AppException(
                "UNSUPPORTED_MEDIA_TYPE", "Image signature does not match type", 415
            )
        result.append((mime, content))
    return result


def _item(row):
    servings = row.get("reference_servings")
    food_id = row.get("vietfood_food_id")
    record, definitions = vietfood.catalog_record(food_id)
    recipe = vietfood.reference_recipes().get(food_id) if servings else None
    if servings and not recipe:
        ref_g = (
            float(record["reference_serving"]["grams"])
            if record and record.get("reference_serving", {}).get("grams")
            else float(row.get("default_portion_g") or 100)
        )
        grams = round(float(servings) * ref_g, 2)
        servings = None
    else:
        grams = (
            None
            if servings
            else float(row["confirmed_weight_g"] or row.get("estimated_weight_g") or 0)
        )
    confidence = float(row["confidence"]) if row.get("confidence") is not None else None
    known = (
        nutrition_service.catalog_portion(record["nutrition"], definitions, grams)
        if record and grams is not None
        else nutrition_service.portion(
            row, grams or 0, keys=nutrition_service.LEGACY_KEYS
        )
    )
    if servings and recipe:
        known = nutrition_service.catalog_portion(
            {
                "values": recipe.get("values", {}),
                "extra_values": recipe.get("extra_values", {}),
            },
            definitions,
            float(servings) * 100,
        )
        display = nutrition_service.display_portion(known)
    elif record and grams is not None:
        display = nutrition_service.resolved_catalog_portion(
            food_id, record["nutrition"], definitions, grams
        )
    else:
        display = nutrition_service.resolved_legacy_portion(row, grams or 0)
    statuses = vietfood.allergen_statuses(food_id)
    evidences = vietfood.allergen_evidence(food_id)
    return {
        "itemId": row["meal_item_id"],
        "dishId": row["food_id"],
        "name": row["name"],
        "grams": grams,
        "referenceServings": float(servings) if servings else None,
        "seasoning": row.get("seasoning"),
        "confidence": confidence,
        "portionConfidence": confidence,
        "portionMethod": "reference_object" if confidence is not None else "unknown",
        "entityType": row.get("entity_type") or "DISH",
        "bbox": row.get("bbox") if isinstance(row.get("bbox"), dict) else None,
        "regions": json.loads(row.get("image_regions") or "[]"),
        "isEstimate": not nutrition_service.quantity_confirmed(row),
        "nutrition": display,
        "_knownNutrition": known,
        "allergens": [
            {"code": code, "status": status}
            for code, status in statuses.items()
            if status in {"contains", "possible"}
        ],
        "allergenEvidence": {
            code: evidences[code]
            for code, status in statuses.items()
            if status in {"contains", "possible"} and code in evidences
        },
    }


def owned(db, session_id, meal_id, lock=False):
    row = meal_repository.find_owned(db, meal_id, session_id, lock)
    if not row:
        raise AppException("NOT_FOUND", "Meal not found", 404)
    return row


def require_original_image(meal, image_index, content):
    digests = json.loads(meal.get("image_digests") or "[]")
    if (
        image_index >= len(digests)
        or digests[image_index] != sha256(content).hexdigest()
    ):
        raise AppException("MEAL_IMAGE_MISMATCH", "Choose the original meal image", 422)


def nutrition_inputs(db, session_id, meal_id, expected_revision):
    row = owned(db, session_id, meal_id)
    if expected_revision is not None and row["revision"] != expected_revision:
        raise AppException("STALE_MEAL", "Meal has changed; reload the draft", 409)
    return row, meal_repository.items(db, meal_id)


def full_nutrition(db, session_id, meal_id, expected_revision):
    row, items = nutrition_inputs(db, session_id, meal_id, expected_revision)
    if not items or any(
        not nutrition_service.quantity_confirmed(item) for item in items
    ):
        raise AppException(
            "VALIDATION_ERROR", "Confirm the weight of all dishes first", 422
        )
    metrics = nutrition_service.calculate(items, include_estimates=True)
    for metric in metrics:
        for key in ("value", "availableSubtotal"):
            if metric[key] is not None:
                metric[key] = round(metric[key], 2)
    return {"revision": row["revision"], "metrics": metrics}


def detail(db, session_id, meal_id):
    row = owned(db, session_id, meal_id)
    items = [_item(item) for item in meal_repository.items(db, meal_id)]
    keys = nutrition_service.CATALOG_KEYS
    confirmed = [item for item in items if not item["isEstimate"]]
    totals = nutrition_service.meal_totals(confirmed)
    known_totals = (
        {key: totals[key] for key in keys} if confirmed else {key: None for key in keys}
    )
    recognition = _recognition(row) if row["status"] == "draft" else []
    return {
        "mealId": meal_id,
        "householdId": row["household_id"],
        "mealType": row.get("meal_type"),
        "eatenAt": row["eaten_at"],
        "status": row["status"],
        "revision": row["revision"],
        "items": items,
        "confidence": (
            round(
                sum(
                    item["confidence"]
                    for item in items
                    if item["confidence"] is not None
                )
                / len([item for item in items if item["confidence"] is not None]),
                3,
            )
            if any(item["confidence"] is not None for item in items)
            else None
        ),
        "totals": totals,
        "knownTotals": known_totals,
        "missingNutrients": [],
        "memberIds": meal_repository.member_ids(db, meal_id),
        "isEstimate": any(item["isEstimate"] for item in items) or bool(recognition),
        "warnings": json.loads(row.get("warnings") or "[]"),
        "recognition": recognition,
        "imageDigests": json.loads(row.get("image_digests") or "[]"),
    }


def _require_portion(db, dish_id, grams, servings):
    dish = dish_repository.find(db, dish_id)
    if not dish:
        raise AppException("NOT_FOUND", "Dish not found", 404)
    reference_recipe = dish.get("entity_type") == "RECIPE"
    if reference_recipe and (servings is None or grams is not None):
        raise AppException(
            "VALIDATION_ERROR", "Choose a reference serving for this recipe", 422
        )
    if not reference_recipe and (grams is None or servings is not None):
        raise AppException("VALIDATION_ERROR", "Provide grams for this dish", 422)
    return dish


def create_manual(db, session_id, payload):
    consent_service.require(
        db, session_id, payload.household_id, "store_health_profile"
    )
    for member_id in payload.member_ids:
        if member(db, session_id, member_id)["household_id"] != payload.household_id:
            raise AppException("NOT_FOUND", "Member not found", 404)
    for item in payload.items:
        _require_portion(db, item.dish_id, item.grams, item.reference_servings)
    eaten_at = payload.eaten_at or datetime.now(UTC)
    if eaten_at.tzinfo is not None:
        eaten_at = eaten_at.astimezone(UTC).replace(tzinfo=None)
    meal_id = meal_repository.create(
        db, payload.household_id, payload.meal_type, eaten_at, 0, False, "[]"
    )
    for member_id in payload.member_ids:
        meal_repository.add_member(db, meal_id, member_id)
    for item in payload.items:
        item_id = meal_repository.add_item(db, meal_id, item.dish_id, item.grams)
        meal_repository.update_item(
            db,
            meal_id,
            item_id,
            item.dish_id,
            item.grams,
            None,
            item.reference_servings,
        )
    return detail(db, session_id, meal_id)


def analyze(
    db,
    session_id,
    household_id,
    images,
    meal_type,
    eaten_at,
    member_ids,
    use_external_vision,
    reference_object=None,
    portion_method=None,
):
    consent_service.require(
        db, session_id, household_id, "store_health_profile"
    ) if member_ids else consent_service.get(db, session_id, household_id)
    for member_id in member_ids:
        if member(db, session_id, member_id)["household_id"] != household_id:
            raise AppException("NOT_FOUND", "Member not found", 404)
    mode = vision_service.mode()
    if mode == "http":
        if not use_external_vision:
            raise AppException(
                "VISION_UNAVAILABLE", "External vision was not requested", 503
            )
        consent_service.require(
            db, session_id, household_id, "send_image_to_ai_provider"
        )
    recognition = None
    used_local_vietfood = mode == "vietfood"
    if used_local_vietfood:
        recognition, warnings = vietfood.recognize(db, images)
        detections = []
    else:
        try:
            if vision_service.uses_vietfood_http():
                recognition, warnings = vietfood.recognize_remote(db, images)
                detections = []
            else:
                detections, warnings = vision_service.recognize(
                    images, reference_object, portion_method
                )
                if detections and all("vietfoodClassId" in d for d in detections):
                    recognition = vietfood.http_suggestions(db, detections)
                    detections = []
        except AppException as error:
            if (
                error.code != "VISION_UNAVAILABLE"
                or not vision_service.local_fallback_ready()
            ):
                raise
            recognition, warnings = vietfood.recognize(db, images)
            detections = []
            used_local_vietfood = True
            logger.info(
                "Vision fallback provider=vietfood_local fallback_reason=%s",
                vision_service.http_failure_reason(error),
            )
    if recognition and used_local_vietfood:
        for item in recognition:
            item.setdefault("provider", "vietfood_local")
    meal_id = meal_repository.create(
        db,
        household_id,
        meal_type,
        eaten_at or datetime.now(UTC).replace(tzinfo=None),
        len(images),
        True,
        json.dumps(warnings),
        image_digests=json.dumps(
            [sha256(content).hexdigest() for _, content in images]
        ),
    )
    for member_id in member_ids:
        meal_repository.add_member(db, meal_id, member_id)
    if (
        recognition
        and (vision_service.mode() == "vietfood" or used_local_vietfood)
        and vision_feedback.enabled()
    ):
        vision_feedback.record_suggestions(db, session_id, meal_id, recognition)
    if recognition:
        for suggestion_id, suggestion in enumerate(recognition, 1):
            suggestion["suggestionId"] = suggestion_id
        meal_repository.set_recognition(db, meal_id, json.dumps(recognition))
    for detection in detections:
        if not isinstance(detection, dict) or not isinstance(
            detection.get("name"), str
        ):
            continue
        entity_type = str(
            detection.get("entityType") or detection.get("entity_type") or "DISH"
        ).upper()
        if entity_type == "NON_FOOD":
            warnings.append("NON_FOOD")
            continue
        food = dish_repository.match_name(db, detection["name"])
        if not food:
            warnings.append(f"Unmatched dish: {detection['name'][:100]}")
            continue
        grams = detection.get("grams") or food.get("default_portion_g")
        if grams is None or not 0 < float(grams) <= 10000:
            warnings.append(f"Portion unknown: {food['name']}")
            continue
        confidence = detection.get("confidence")
        numeric_confidence = (
            confidence
            if isinstance(confidence, (int, float)) and 0 <= confidence <= 1
            else None
        )
        if numeric_confidence is not None:
            if numeric_confidence < 0.45:
                warnings.append("LOW_CONFIDENCE")
            elif numeric_confidence <= 0.75:
                warnings.append("AMBIGUITY_NEEDS_CONFIRMATION")
        image_index = detection.get("imageIndex", 0)
        regions = (
            [{"imageIndex": image_index, "bbox": detection["bbox"]}]
            if vision_service.mode() == "http"
            and detection.get("bbox") is not None
            and image_index < len(images)
            else None
        )
        meal_repository.add_item(
            db,
            meal_id,
            food["food_id"],
            grams,
            confidence=numeric_confidence,
            image_regions=json.dumps(regions) if regions else None,
        )
    if not detections and not recognition:
        warnings.append("No dishes recognized; add items manually")
    db.execute(
        "UPDATE MEAL SET warnings = %s WHERE meal_id = %s",
        (json.dumps(warnings), meal_id),
    )
    return detail(db, session_id, meal_id)


def change_item(db, session_id, meal_id, item_id, payload):
    row = owned(db, session_id, meal_id, lock=True)
    if row["status"] != "draft":
        raise AppException("MEAL_LOCKED", "Confirmed meal cannot be edited", 409)
    current = next(
        (
            item
            for item in meal_repository.items(db, meal_id)
            if item["meal_item_id"] == item_id
        ),
        None,
    )
    if not current:
        raise AppException("NOT_FOUND", "Meal item not found", 404)
    food_id = payload.dish_id or current["food_id"]
    changed_dish = food_id != current["food_id"]
    grams, servings = payload.grams, payload.reference_servings
    if grams is not None:
        servings = None
    if grams is None and servings is None and not changed_dish:
        servings = current.get("reference_servings")
        if servings is None or not vietfood.reference_recipes():
            grams = current["confirmed_weight_g"] or current["estimated_weight_g"]
            if grams is None and servings is not None:
                dish_row = dish_repository.find(db, food_id)
                ref_g = float((dish_row or {}).get("default_portion_g") or 100)
                grams = round(float(servings) * ref_g, 2)
            servings = None
    _require_portion(db, food_id, grams, servings)
    _save_revision(db, meal_id, row, "update_item")
    meal_repository.update_item(
        db,
        meal_id,
        item_id,
        food_id,
        grams,
        payload.seasoning if payload.seasoning is not None else current["seasoning"],
        servings,
    )
    if changed_dish:
        db.execute(
            """UPDATE MEAL_ITEM SET estimated_weight_g = NULL, confidence = NULL
               WHERE meal_id = %s AND meal_item_id = %s""",
            (meal_id, item_id),
        )
    if vision_feedback.enabled() and food_id != current["food_id"]:
        feedback_repository.corrected(db, meal_id, item_id)
    meal_repository.increment_revision(db, meal_id)
    return detail(db, session_id, meal_id)


def add_item(db, session_id, meal_id, payload, *, region_image=None):
    row = owned(db, session_id, meal_id, lock=True)
    if row["status"] != "draft":
        raise AppException("MEAL_LOCKED", "Confirmed meal cannot be edited", 409)
    regions = []
    if payload.region is not None:
        if (
            not payload.confirm_weight
            or payload.suggestion_id is not None
            or payload.recognition_id is not None
            or payload.expected_revision is None
        ):
            raise AppException(
                "VALIDATION_ERROR", "Confirm the manually labeled portion", 422
            )
        if row["revision"] != payload.expected_revision:
            raise AppException("STALE_MEAL", "Meal has changed; reload the draft", 409)
        if payload.region.image_index >= len(
            json.loads(row.get("image_digests") or "[]")
        ):
            raise AppException(
                "INVALID_BBOX", "The selected image does not belong to this meal", 422
            )
        if region_image is not None:
            require_original_image(row, payload.region.image_index, region_image)
        regions = [payload.region.model_dump(by_alias=True, mode="json")]
    if not payload.dish_id:
        raise AppException("VALIDATION_ERROR", "dishId required", 422)
    dish = _require_portion(
        db, payload.dish_id, payload.grams, payload.reference_servings
    )
    suggestions = _recognition(row)
    suggestion = None
    if payload.suggestion_id:
        suggestion = next(
            (
                item
                for item in suggestions
                if item["suggestionId"] == payload.suggestion_id
            ),
            None,
        )
        if suggestion is None:
            raise AppException("CONFLICT", "Gợi ý này đã được xử lý.", 409)
        if not payload.confirm_weight or payload.dish_id not in {
            item["dishId"] for item in suggestion["dishes"]
        }:
            raise AppException(
                "VALIDATION_ERROR", "Chọn biến thể và xác nhận gram.", 422
            )
        regions = suggestion.get("regions", [])
    _save_revision(db, meal_id, row, "add_item")
    predicted_grams = (
        suggestion.get("grams")
        if (suggestion and suggestion.get("grams") is not None)
        else payload.grams
    )
    predicted_conf = suggestion.get("confidence") if suggestion else None
    item_id = meal_repository.add_item(
        db,
        meal_id,
        payload.dish_id,
        predicted_grams,
        payload.seasoning,
        confidence=predicted_conf,
        image_regions=json.dumps(regions) if regions else None,
    )
    if payload.confirm_weight or payload.reference_servings is not None:
        meal_repository.update_item(
            db,
            meal_id,
            item_id,
            payload.dish_id,
            payload.grams,
            payload.seasoning,
            payload.reference_servings,
        )
    recognition_id = (
        suggestion.get("recognitionId") if suggestion else payload.recognition_id
    )
    vision_feedback.attach(db, session_id, meal_id, recognition_id, item_id)
    if suggestion:
        meal_repository.set_recognition(
            db,
            meal_id,
            json.dumps([item for item in suggestions if item != suggestion]),
        )
    meal_repository.increment_revision(db, meal_id)
    if (
        settings.continuous_learning_enabled
        and payload.region is not None
        and region_image is not None
    ):
        region_learning.enqueue(db, dish, payload, region_image)
    return detail(db, session_id, meal_id)


def _recognition(row):
    return json.loads(row.get("recognition_json") or "[]")


def dismiss_recognition(db, session_id, meal_id, suggestion_ids):
    row = owned(db, session_id, meal_id, lock=True)
    if row["status"] != "draft":
        raise AppException("MEAL_LOCKED", "Bữa ăn đã ghi nhận.", 409)
    selected = set(suggestion_ids)
    current = _recognition(row)
    remaining = [item for item in current if item["suggestionId"] not in selected]
    if len(remaining) != len(current):
        _save_revision(db, meal_id, row, "dismiss_recognition")
        meal_repository.set_recognition(db, meal_id, json.dumps(remaining))
        meal_repository.increment_revision(db, meal_id)
    return detail(db, session_id, meal_id)


def remove_item(db, session_id, meal_id, item_id):
    row = owned(db, session_id, meal_id, lock=True)
    if row["status"] != "draft":
        raise AppException("MEAL_LOCKED", "Confirmed meal cannot be edited", 409)
    current = next(
        (
            item
            for item in meal_repository.items(db, meal_id)
            if item["meal_item_id"] == item_id
        ),
        None,
    )
    if not current:
        raise AppException("NOT_FOUND", "Meal item not found", 404)
    _save_revision(db, meal_id, row, "delete_item")
    meal_repository.delete_item(db, meal_id, item_id)
    meal_repository.increment_revision(db, meal_id)
    return detail(db, session_id, meal_id)


def _save_revision(db, meal_id, meal, action):
    snapshot = {
        "eatenAt": str(meal["eaten_at"]),
        "mealType": meal.get("meal_type"),
        "imageCount": meal.get("image_count", 0),
        "isEstimate": bool(meal.get("is_estimate", True)),
        "warnings": meal.get("warnings") or "[]",
        "recognition": _recognition(meal),
        "items": [
            {
                key: item.get(key)
                for key in (
                    "meal_item_id",
                    "food_id",
                    "estimated_weight_g",
                    "confirmed_weight_g",
                    "reference_servings",
                    "image_regions",
                    "seasoning",
                    "confidence",
                )
            }
            for item in meal_repository.items(db, meal_id)
        ],
        "memberIds": meal_repository.member_ids(db, meal_id),
    }
    meal_repository.save_revision(
        db, meal_id, meal["revision"], action, json.dumps(snapshot, default=str)
    )


def undo(db, session_id, meal_id, steps):
    meal = owned(db, session_id, meal_id, lock=True)
    if meal["status"] != "draft":
        raise AppException("MEAL_LOCKED", "Confirmed meal cannot be undone", 409)
    target_revision = meal["revision"] - steps
    snapshot_row = (
        meal_repository.get_revision(db, meal_id, target_revision)
        if target_revision >= 1
        else None
    )
    if not snapshot_row:
        raise AppException("NOTHING_TO_UNDO", "No earlier meal revision", 409)
    snapshot = json.loads(snapshot_row["snapshot_json"])
    db.execute(
        """UPDATE MEAL SET eaten_at = %s, meal_type = %s, revision = %s,
           image_count = %s, is_estimate = %s, warnings = %s
           WHERE meal_id = %s""",
        (
            snapshot["eatenAt"],
            snapshot["mealType"],
            target_revision,
            snapshot["imageCount"],
            snapshot["isEstimate"],
            snapshot["warnings"],
            meal_id,
        ),
    )
    feedback_enabled = vision_feedback.enabled()
    before = (
        {
            item["meal_item_id"]: item["food_id"]
            for item in meal_repository.items(db, meal_id)
        }
        if feedback_enabled
        else {}
    )
    meal_repository.replace_items(db, meal_id, snapshot["items"])
    meal_repository.set_recognition(
        db, meal_id, json.dumps(snapshot.get("recognition", []))
    )
    if feedback_enabled:
        for item in snapshot["items"]:
            if before.get(item["meal_item_id"]) != item["food_id"]:
                feedback_repository.corrected(db, meal_id, item["meal_item_id"])
    meal_repository.set_member_ids(db, meal_id, snapshot["memberIds"])
    assessment_repository.invalidate_for_meal(db, meal_id)
    meal_repository.delete_revisions_from(db, meal_id, target_revision)
    can_undo = bool(
        target_revision > 1
        and meal_repository.get_revision(db, meal_id, target_revision - 1)
    )
    return {
        "revision": target_revision,
        "canUndo": can_undo,
        "meal": detail(db, session_id, meal_id),
    }


def journal(
    db, session_id, member_id, from_date, to_date, limit, cursor, status="confirmed"
):
    if member_id:
        member(db, session_id, member_id)
    rows = meal_repository.list_confirmed(
        db, session_id, member_id, from_date, to_date, limit, cursor, status
    )
    data = []
    for row in rows:
        items = meal_repository.items(db, row["meal_id"])
        assessments = assessment_repository.list_for_meal(db, row["meal_id"])
        data.append(
            {
                "mealId": row["meal_id"],
                "householdId": row["household_id"],
                "status": row["status"],
                "eatenAt": row["eaten_at"],
                "mealType": row.get("meal_type"),
                "thumbnailUrl": None,
                "itemNames": [item["name"] for item in items],
                "totals": nutrition_service.totals(
                    [
                        _item(item)
                        for item in items
                        if item["confirmed_weight_g"] is not None
                    ]
                ),
                "levels": [
                    {
                        "memberId": assessment["member_id"],
                        "level": assessment["suitability_level"],
                    }
                    for assessment in assessments
                ],
            }
        )
    return {
        "data": data,
        "meta": {"nextCursor": rows[-1]["meal_id"] if len(rows) == limit else None},
    }


def delete(db, session_id, meal_id):
    row = owned(db, session_id, meal_id, lock=True)
    meal_repository.delete_meal(db, row["meal_id"])

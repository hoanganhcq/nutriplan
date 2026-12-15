"""Continuous-learning feedback store and YOLO/Portion dataset exporter."""

from __future__ import annotations

import io
import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from threading import Lock

from app.core.config import settings
from app.core.exceptions import AppException
from app.services import meal_service, vietfood, vision_feedback

ALLOWED_VERDICTS = (
    "correct",
    "wrong_dish",
    "wrong_portion",
    "missed_dish",
    "false_positive",
)
_DATASET_LOCK = Lock()


def dataset_root() -> Path:
    configured_path = Path(settings.continuous_learning_dir)
    if configured_path.is_absolute():
        return configured_path
    return vietfood.ROOT / configured_path


def _base_class_lookup() -> dict[str, tuple[int, str]]:
    _, kb, _, _ = vietfood._catalog()
    lookup: dict[str, tuple[int, str]] = {}
    for entry in kb["mapping"]["entries"]:
        cid = entry.get("dataset_class_id")
        label = entry.get("model_label", "")
        if isinstance(cid, int):
            for fid in entry.get("candidate_food_ids", ()):
                lookup.setdefault(fid, (cid, label))
    return lookup


def _resolve_training_class(
    root: Path, vietfood_id: str | None, dish_name: str
) -> tuple[int | None, str, bool]:
    if not vietfood_id:
        return None, dish_name, False
    base = _base_class_lookup()
    if vietfood_id in base:
        cid, label = base[vietfood_id]
        return cid, label, False

    ext_path = root / "extended_classes.json"
    ext: dict[str, dict] = {}
    if ext_path.is_file():
        try:
            ext = json.loads(ext_path.read_text(encoding="utf-8"))
        except ValueError:
            ext = {}
    if vietfood_id in ext:
        row = ext[vietfood_id]
        return int(row["classId"]), str(row["label"]), True

    next_id = max([67, *(int(v["classId"]) for v in ext.values())]) + 1
    ext[vietfood_id] = {
        "classId": next_id,
        "vietfoodFoodId": vietfood_id,
        "label": dish_name,
    }
    root.mkdir(parents=True, exist_ok=True)
    ext_path.write_text(
        json.dumps(ext, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return next_id, dish_name, True


def _xyxy_to_yolo(bbox) -> tuple[float, float, float, float] | None:
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        return None
    try:
        x1, y1, x2, y2 = [float(v) for v in bbox]
    except (TypeError, ValueError):
        return None
    if not (0.0 <= x1 < x2 <= 1.0 and 0.0 <= y1 < y2 <= 1.0):
        return None
    xc = round((x1 + x2) / 2.0, 6)
    yc = round((y1 + y2) / 2.0, 6)
    w = round(x2 - x1, 6)
    h = round(y2 - y1, 6)
    return xc, yc, w, h


def _save_stripped_jpeg(dest: Path, raw: bytes) -> bool:
    try:
        from PIL import Image, ImageOps

        with Image.open(io.BytesIO(raw)) as img:
            clean = ImageOps.exif_transpose(img).convert("RGB")
            dest.parent.mkdir(parents=True, exist_ok=True)
            clean.save(dest, format="JPEG", quality=92)
        return True
    except Exception:
        return False


def _detect_provider(meal: dict, recognition: list[dict], warnings: list[str]) -> str:
    for entry in recognition:
        if isinstance(entry, dict) and entry.get("provider"):
            return str(entry["provider"])
    if settings.vision_provider in {"vietfood", "http", "mock"}:
        return (
            "vietfood_local"
            if settings.vision_provider == "vietfood"
            else settings.vision_provider
        )
    return "manual_or_unknown"


def _model_version_tag(provider_used: str) -> str:
    try:
        return f"vietfood:{vision_feedback.model_version()[:24]}"
    except Exception:
        return f"{provider_used}:v1"


def _meal_items_for_training(db, meal_id: int) -> list[dict]:
    return db.execute(
        """SELECT i.meal_item_id, i.food_id, i.estimated_weight_g,
                  i.confirmed_weight_g, i.reference_servings,
                  i.confidence, i.image_regions,
                  d.name, d.vietfood_food_id, d.default_portion_g
           FROM MEAL_ITEM i
           JOIN FOOD_ITEM d ON d.food_id = i.food_id
           WHERE i.meal_id = %s
           ORDER BY i.meal_item_id""",
        (meal_id,),
    ).fetchall()


def _refresh_dataset_card(root: Path) -> dict:
    manifest_path = root / "manifest.jsonl"
    total = 0
    yolo_images = 0
    portion_count = 0
    ratings: list[int] = []
    abs_errors: list[float] = []
    by_verdict: dict[str, int] = {}
    by_provider: dict[str, int] = {}

    if manifest_path.is_file():
        for line in manifest_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            total += 1
            if rec.get("labelRelpath"):
                yolo_images += 1
            portion_count += int(rec.get("exportedPortionItems") or 0)
            if isinstance(rec.get("rating"), int):
                ratings.append(rec["rating"])
            verdict = str(rec.get("verdict") or "unknown")
            by_verdict[verdict] = by_verdict.get(verdict, 0) + 1
            prov = str(rec.get("providerUsed") or "unknown")
            by_provider[prov] = by_provider.get(prov, 0) + 1
            for ann in rec.get("annotations", ()):
                err = ann.get("absGramError")
                if isinstance(err, (int, float)):
                    abs_errors.append(float(err))

    correct_count = by_verdict.get("correct", 0)
    summary = {
        "datasetVersion": "1.0",
        "updatedAt": datetime.now(UTC).isoformat(),
        "totalEvaluations": total,
        "yoloLabeledSamples": yolo_images,
        "portionRegressionSamples": portion_count,
        "avgUserRating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        "correctRatePct": round(correct_count * 100.0 / total, 1) if total else None,
        "portionMaeGrams": (
            round(sum(abs_errors) / len(abs_errors), 2) if abs_errors else None
        ),
        "byVerdict": by_verdict,
        "byProvider": by_provider,
    }
    root.mkdir(parents=True, exist_ok=True)
    (root / "dataset_card.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def dataset_summary() -> dict:
    root = dataset_root()
    card = root / "dataset_card.json"
    if card.is_file():
        try:
            return json.loads(card.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {
        "datasetVersion": "1.0",
        "updatedAt": None,
        "totalEvaluations": 0,
        "yoloLabeledSamples": 0,
        "portionRegressionSamples": 0,
        "avgUserRating": None,
        "correctRatePct": None,
        "portionMaeGrams": None,
        "byVerdict": {},
        "byProvider": {},
    }


def submit_feedback(
    db,
    session_id: int,
    meal_id: int,
    *,
    verdict: str,
    rating: int,
    comment: str | None = None,
    image_bytes: bytes | None = None,
    image_index: int = 0,
) -> dict:
    """Record user evaluation of model predictions and persist training artifacts."""
    if verdict not in ALLOWED_VERDICTS:
        raise AppException("VALIDATION_ERROR", "Invalid feedback verdict", 422)
    if not isinstance(rating, int) or not 1 <= rating <= 5:
        raise AppException("VALIDATION_ERROR", "Rating must be between 1 and 5", 422)

    meal = meal_service.owned(db, session_id, meal_id)
    digests = json.loads(meal.get("image_digests") or "[]")
    image_sha = None
    if image_bytes is not None:
        meal_service.require_original_image(meal, image_index, image_bytes)
        image_sha = sha256(image_bytes).hexdigest()
    elif digests and 0 <= image_index < len(digests):
        image_sha = digests[image_index]

    recognition = json.loads(meal.get("recognition_json") or "[]")
    warnings = json.loads(meal.get("warnings") or "[]")
    provider_used = _detect_provider(meal, recognition, warnings)
    version_tag = _model_version_tag(provider_used)
    cleaned_comment = (comment or "").strip()[:500] or None

    root = dataset_root()
    items = _meal_items_for_training(db, meal_id)

    annotations = []
    yolo_lines = []
    portion_records = []

    with _DATASET_LOCK:
        for row in items:
            vf_id = row.get("vietfood_food_id")
            class_id, class_label, is_extended = _resolve_training_class(
                root, vf_id, row["name"]
            )
            pred_g = (
                float(row["estimated_weight_g"])
                if row.get("estimated_weight_g") is not None
                else None
            )
            conf_g = (
                float(row["confirmed_weight_g"])
                if row.get("confirmed_weight_g") is not None
                else None
            )
            abs_err = (
                round(abs(conf_g - pred_g), 2)
                if (pred_g is not None and conf_g is not None)
                else None
            )
            regions = json.loads(row.get("image_regions") or "[]")
            item_bboxes = []
            for reg in regions:
                if not isinstance(reg, dict):
                    continue
                if int(reg.get("imageIndex", 0)) != image_index:
                    continue
                yolo_box = _xyxy_to_yolo(reg.get("bbox"))
                if yolo_box and class_id is not None:
                    xc, yc, w, h = yolo_box
                    yolo_lines.append(
                        f"{class_id} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}"
                    )
                    item_bboxes.append(reg["bbox"])

            ann = {
                "mealItemId": row["meal_item_id"],
                "foodId": row["food_id"],
                "vietfoodFoodId": vf_id,
                "dishName": row["name"],
                "trainingClassId": class_id,
                "trainingClassLabel": class_label,
                "isExtendedClass": is_extended,
                "predictedGrams": pred_g,
                "confirmedGrams": conf_g,
                "absGramError": abs_err,
                "confidence": (
                    float(row["confidence"])
                    if row.get("confidence") is not None
                    else None
                ),
                "bboxes": item_bboxes,
            }
            annotations.append(ann)
            if conf_g is not None:
                portion_records.append(ann)

        unmatched_predictions = [
            {
                "suggestionId": s.get("suggestionId"),
                "predictedName": s.get("name"),
                "predictedClassId": s.get("class_id"),
                "predictedGrams": s.get("grams"),
                "confidence": s.get("confidence"),
                "regions": s.get("regions", []),
            }
            for s in recognition
            if isinstance(s, dict)
        ]

        payload_doc = {
            "confirmedAnnotations": annotations,
            "pendingOrDismissedSuggestions": unmatched_predictions,
            "warnings": warnings,
        }

        sample_id = db.execute(
            """INSERT INTO VISION_TRAINING_SAMPLE
               (meal_id, session_id, household_id, provider_used, model_version,
                image_sha256, verdict, user_rating, annotations_json, comment,
                exported_yolo_boxes, exported_portion_items)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                meal_id,
                session_id,
                meal["household_id"],
                provider_used,
                version_tag,
                image_sha,
                verdict,
                rating,
                json.dumps(payload_doc, ensure_ascii=False),
                cleaned_comment,
                len(yolo_lines),
                len(portion_records),
            ),
        ).lastrowid

        sha_prefix = (image_sha or "noimg")[:12]
        stem = f"meal{meal_id}_s{sample_id}_{sha_prefix}"
        image_relpath = None
        label_relpath = None

        if image_bytes is not None:
            img_dest = root / "images" / f"{stem}.jpg"
            if _save_stripped_jpeg(img_dest, image_bytes):
                image_relpath = f"images/{stem}.jpg"

        if yolo_lines:
            lbl_dest = root / "labels" / f"{stem}.txt"
            lbl_dest.parent.mkdir(parents=True, exist_ok=True)
            lbl_dest.write_text("\n".join(yolo_lines) + "\n", encoding="utf-8")
            label_relpath = f"labels/{stem}.txt"

        if image_relpath or label_relpath:
            db.execute(
                """UPDATE VISION_TRAINING_SAMPLE
                   SET image_relpath = %s, label_relpath = %s
                   WHERE sample_id = %s""",
                (image_relpath, label_relpath, sample_id),
            )

        created_iso = datetime.now(UTC).isoformat()
        root.mkdir(parents=True, exist_ok=True)
        if portion_records:
            with (root / "portion_regression.jsonl").open("a", encoding="utf-8") as fp:
                for rec in portion_records:
                    fp.write(
                        json.dumps(
                            {
                                "sampleId": sample_id,
                                "mealId": meal_id,
                                "createdAt": created_iso,
                                "providerUsed": provider_used,
                                "modelVersion": version_tag,
                                "verdict": verdict,
                                "rating": rating,
                                "imageSha256": image_sha,
                                "imageRelpath": image_relpath,
                                **rec,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )

        manifest_entry = {
            "sampleId": sample_id,
            "mealId": meal_id,
            "createdAt": created_iso,
            "providerUsed": provider_used,
            "modelVersion": version_tag,
            "verdict": verdict,
            "rating": rating,
            "comment": cleaned_comment,
            "imageSha256": image_sha,
            "imageRelpath": image_relpath,
            "labelRelpath": label_relpath,
            "exportedYoloBoxes": len(yolo_lines),
            "exportedPortionItems": len(portion_records),
            "annotations": annotations,
            "unmatchedPredictions": unmatched_predictions,
        }
        with (root / "manifest.jsonl").open("a", encoding="utf-8") as fp:
            fp.write(json.dumps(manifest_entry, ensure_ascii=False) + "\n")

        summary = _refresh_dataset_card(root)

    return {
        "sampleId": sample_id,
        "mealId": meal_id,
        "providerUsed": provider_used,
        "modelVersion": version_tag,
        "verdict": verdict,
        "rating": rating,
        "comment": cleaned_comment,
        "imageStored": bool(image_relpath),
        "yoloBoxesExported": len(yolo_lines),
        "portionSamplesExported": len(portion_records),
        "datasetSummary": summary,
    }


def list_meal_feedback(db, session_id: int, meal_id: int) -> dict:
    meal_service.owned(db, session_id, meal_id)
    rows = db.execute(
        """SELECT sample_id, provider_used, model_version, verdict, user_rating,
                  comment, image_relpath, label_relpath,
                  exported_yolo_boxes, exported_portion_items, created_at
           FROM VISION_TRAINING_SAMPLE
           WHERE meal_id = %s
           ORDER BY sample_id DESC""",
        (meal_id,),
    ).fetchall()
    return {
        "mealId": meal_id,
        "samples": [
            {
                "sampleId": r["sample_id"],
                "providerUsed": r["provider_used"],
                "modelVersion": r["model_version"],
                "verdict": r["verdict"],
                "rating": r["user_rating"],
                "comment": r["comment"],
                "imageStored": bool(r["image_relpath"]),
                "yoloBoxesExported": r["exported_yolo_boxes"],
                "portionSamplesExported": r["exported_portion_items"],
                "createdAt": (
                    r["created_at"].isoformat()
                    if hasattr(r["created_at"], "isoformat")
                    else str(r["created_at"])
                ),
            }
            for r in rows
        ],
        "datasetSummary": dataset_summary(),
    }


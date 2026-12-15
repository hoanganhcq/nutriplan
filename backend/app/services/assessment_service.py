import json

from app.core.exceptions import AppException
from app.repositories import assessment_repository, meal_repository, member_repository
from app.services import meal_guidance, meal_service, nutrition_service
from app.services.ownership import member

NUTRITION_SUMMARY = {
    "level": "NUTRITION_SUMMARY",
    "reasons": [],
    "rulesetVersion": None,
}


def _output(db, session_id, meal, assessment):
    profile = member(db, session_id, assessment["member_id"])
    reasons = json.loads(assessment.get("reasons") or "[]")
    return {
        "assessmentId": assessment["assessment_id"],
        "memberId": assessment["member_id"],
        "mealRevision": assessment["meal_revision"],
        "profileVersion": assessment["profile_version"],
        "level": assessment["suitability_level"],
        "reasons": reasons,
        "rulesetVersion": assessment.get("ruleset_version"),
        "hardConstraintsPassed": assessment["suitability_level"]
        not in {
            "RED",
            "INSUFFICIENT_DATA",
            "NUTRITION_SUMMARY",
        },
        "keyMetrics": meal_service.detail(db, session_id, meal["meal_id"])["totals"],
        "alternatives": [],
        "stale": (
            assessment["meal_revision"] != meal["revision"]
            or assessment["profile_version"] != profile.get("profile_version", 1)
        ),
    }


def assess(db, session_id, meal_id, member_ids=None):
    meal = meal_service.owned(db, session_id, meal_id, lock=True)
    if meal["status"] != "draft":
        raise AppException("MEAL_LOCKED", "Confirmed meal cannot be reassessed", 409)
    selected_ids = list(dict.fromkeys(member_ids or []))
    if not selected_ids:
        selected_ids = meal_repository.member_ids(db, meal_id)
    if not selected_ids:
        selected_ids = [
            row["member_id"]
            for row in member_repository.list_by_household(db, meal["household_id"])
        ]
    if not selected_ids:
        raise AppException(
            "PROFILE_INCOMPLETE", "No household members are available", 422
        )

    results = []
    for member_id in selected_ids:
        profile = member(db, session_id, member_id)
        if profile["household_id"] != meal["household_id"]:
            raise AppException("NOT_FOUND", "Member not found", 404)
        assessment_repository.save(
            db,
            meal_id,
            member_id,
            NUTRITION_SUMMARY,
            meal["revision"],
            profile.get("profile_version", 1),
        )
        saved = assessment_repository.find_for_meal_member(db, meal_id, member_id)
        results.append(_output(db, session_id, meal, saved))
    return {
        "mealId": meal_id,
        "assessments": results,
        "warnings": json.loads(meal.get("warnings") or "[]"),
    }


def get_assessments(db, session_id, meal_id, member_id=None):
    meal = meal_service.owned(db, session_id, meal_id)
    if member_id is not None:
        profile = member(db, session_id, member_id)
        if profile["household_id"] != meal["household_id"]:
            raise AppException("NOT_FOUND", "Member not found", 404)
    rows = assessment_repository.list_for_meal(db, meal_id)
    if member_id is not None:
        rows = [row for row in rows if row["member_id"] == member_id]
    return {
        "mealId": meal_id,
        "assessments": [_output(db, session_id, meal, row) for row in rows],
        "warnings": json.loads(meal.get("warnings") or "[]"),
    }


def confirm(db, session_id, meal_id, eaten_by=None, note=None):
    meal = meal_service.owned(db, session_id, meal_id, lock=True)
    if meal["status"] != "draft":
        raise AppException("MEAL_LOCKED", "Meal already confirmed", 409)
    foods = meal_repository.items(db, meal_id)
    if not foods or any(
        not nutrition_service.quantity_confirmed(food) for food in foods
    ):
        raise AppException(
            "VALIDATION_ERROR", "Confirm dishes and weights before recording", 422
        )
    if eaten_by is None:
        eaten_by = meal_repository.member_ids(db, meal_id) or [
            row["member_id"] for row in assessment_repository.list_for_meal(db, meal_id)
        ]
    member_ids = list(dict.fromkeys(eaten_by))
    if not member_ids:
        raise AppException(
            "PROFILE_INCOMPLETE", "Add at least one member before confirming", 422
        )
    entries = []
    for member_id in member_ids:
        profile = member(db, session_id, member_id)
        if profile["household_id"] != meal["household_id"]:
            raise AppException("NOT_FOUND", "Member not found", 404)
        assessment_repository.save(
            db,
            meal_id,
            member_id,
            NUTRITION_SUMMARY,
            meal["revision"],
            profile.get("profile_version", 1),
        )
        entries.append({"memberId": member_id, "level": NUTRITION_SUMMARY["level"]})
    meal_repository.set_member_ids(db, meal_id, member_ids)
    confirmed_at = meal_repository.set_confirmation(db, meal_id, note)
    return {
        "mealId": meal_id,
        "status": "confirmed",
        "confirmedAt": confirmed_at,
        "journalEntries": entries,
    }


def explain(db, session_id, assessment_id, max_words):
    assessment = assessment_repository.find_owned(db, assessment_id, session_id)
    if not assessment:
        raise AppException("NOT_FOUND", "Assessment not found", 404)
    profile = member(db, session_id, assessment["member_id"])
    meal = meal_service.detail(db, session_id, assessment["meal_id"])
    guidance = meal_guidance.explain(profile, meal, max_words)
    return {"assessmentId": assessment_id, **guidance}


def explain_meal(db, session_id, meal_id, payload):
    meal = meal_service.detail(db, session_id, meal_id)
    profile = member(db, session_id, payload.member_id)
    if profile["household_id"] != meal["householdId"] or (
        meal["status"] == "confirmed" and payload.member_id not in meal["memberIds"]
    ):
        raise AppException("NOT_FOUND", "Member not found", 404)
    if meal["revision"] != payload.meal_revision:
        raise AppException(
            "MEAL_CHANGED", "Bữa ăn đã thay đổi. Hãy tải lại bản mới.", 409
        )
    if not meal["items"] or any(item["isEstimate"] for item in meal["items"]):
        raise AppException("MEAL_NOT_READY", "Hãy chọn món và xác nhận gram.", 422)
    return {
        "mealId": meal_id,
        "memberId": payload.member_id,
        "mealRevision": meal["revision"],
        **meal_guidance.explain(profile, meal, payload.max_words),
    }

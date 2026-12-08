import asyncio
from io import BytesIO

import pytest
from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import AppException
from app.schemas.e2e import MenuGenerateInput, UndoInput
from app.services import (
    assessment_service,
    meal_service,
    menu_plan_service,
    nutrition_service,
    ownership,
    rule_engine,
    vision_feedback,
    vision_service,
)


def test_nutrition_propagates_unknown_values():
    food = {
        "kcal_per_100g": 120,
        "protein_per_100g": None,
        "carb_per_100g": 10,
        "fat_per_100g": 2,
    }
    item = {"nutrition": nutrition_service.portion(food, 50)}
    assert item["nutrition"]["kcal"] == 60
    known_item = {"nutrition": nutrition_service.portion({**food, "protein_per_100g": 8}, 50)}
    assert nutrition_service.totals([item, known_item])["proteinG"] is None
    assert nutrition_service.totals([item, known_item], allow_partial=True)["proteinG"] == 4
    assert nutrition_service.totals([item], allow_partial=True)["proteinG"] == 0


def test_rule_engine_does_not_claim_safe_without_rules(monkeypatch):
    monkeypatch.setattr(
        "app.services.rule_engine.rule_repository.active_verified", lambda db: []
    )
    result = rule_engine.evaluate(
        None,
        {"allergies": "[]", "health_conditions": "[]"},
        [{"name": "Dish", "source_name": "Source", "kcal_per_100g": 100}],
    )
    assert result["level"] == "INSUFFICIENT_DATA"
    assert not result["hardConstraintsPassed"]


def test_feedback_review_validates_local_model_response(monkeypatch):
    response = {"choices": [{"message": {"content": '{"decision":"accepted"}'}}]}

    def call(path, *, payload, timeout):
        assert path == "/v1/chat/completions"
        assert timeout == 10
        assert payload["messages"][1]["content"] == (
            '{"class": "Fish", "humanLabel": "Tilapia", "variants": ["Tilapia"]}'
        )
        return response

    monkeypatch.setattr(vision_feedback.local_explanation, "request", call)
    assert vision_feedback._moderate("Fish", "Tilapia", ["Tilapia"]) == "accepted"
    response["choices"][0]["message"]["content"] = '{"decision":"anything"}'
    assert vision_feedback._moderate("Fish", "Tilapia", ["Tilapia"]) is None


def test_rule_engine_rejects_verified_allergen(monkeypatch):
    monkeypatch.setattr(
        "app.services.rule_engine.rule_repository.active_verified",
        lambda db: [
            {"rule_type": "general", "subject": "nutrition", "ruleset_version": "v1"},
            {"rule_type": "allergy", "subject": "peanut", "ruleset_version": "v1"},
        ],
    )
    result = rule_engine.evaluate(
        None,
        {"allergies": '["peanut"]', "health_conditions": "[]"},
        [
            {
                "name": "Dish",
                "source_name": "Test source",
                "source_url": "https://example.test",
                "kcal_per_100g": 100,
                "protein_per_100g": 5,
                "carb_per_100g": 10,
                "fat_per_100g": 2,
                "allergen_verified": True,
                "allergen_codes": '["peanut"]',
            }
        ],
    )
    assert result["level"] == "RED"
    assert not result["hardConstraintsPassed"]


def test_rule_engine_never_clears_condition_without_evaluator(monkeypatch):
    monkeypatch.setattr(
        "app.services.rule_engine.rule_repository.active_verified",
        lambda db: [
            {"rule_type": "general", "subject": "nutrition", "ruleset_version": "v1"},
            {"rule_type": "condition", "subject": "diabetes", "ruleset_version": "v1"},
        ],
    )
    result = rule_engine.evaluate(
        None,
        {"allergies": "[]", "health_conditions": '["diabetes"]'},
        [
            {
                "name": "Dish",
                "source_name": "Test source",
                "source_url": "https://example.test",
                "kcal_per_100g": 100,
            }
        ],
    )
    assert result["level"] == "INSUFFICIENT_DATA"


def test_catalog_reports_allergen_matches_and_gaps_even_without_clinical_rules(monkeypatch):
    monkeypatch.setattr(rule_engine.rule_repository, "active_verified", lambda db: [])
    profile = {"health_conditions": [], "allergies": ["peanut", "egg", "wheat", "fish"]}
    foods = [
        {"vietfood_food_id": "NIN_F_15071", "name": "Xôi lạc"},
        {"vietfood_food_id": "NIN_F_1012", "name": "Bánh mì"},
        {"vietfood_food_id": "NIN_F_15056", "name": "Cơm rang"},
        {"vietfood_food_id": "NIN_F_4114", "name": "Cà pháo, muối sổi"},
    ]
    assessment = rule_engine.evaluate(None, profile, foods)
    assert assessment["level"] == "INSUFFICIENT_DATA"
    assert "Reference allergen peanut in Xôi lạc" in assessment["reasons"]
    assert "Unknown allergens egg,wheat,fish in Xôi lạc" in assessment["reasons"]
    assert "Possible allergen wheat in Bánh mì" in assessment["reasons"]
    assert "Reference allergen egg in Cơm rang" in assessment["reasons"]
    assert "Possible allergen fish in Cà pháo, muối sổi" in assessment["reasons"]
    assert "Món tham chiếu có chứa chất gây dị ứng của thành viên." in (
        menu_plan_service._food_issues(profile, foods[0])
    )


def test_invalid_image_signature_rejected():
    image = UploadFile(
        file=BytesIO(b"not a png"),
        filename="bad.png",
        headers={"content-type": "image/png"},
    )
    with pytest.raises(AppException) as error:
        asyncio.run(meal_service.validate_images([image]))
    assert error.value.status_code == 415


def test_mock_vision_is_explicitly_labeled(monkeypatch):
    monkeypatch.setattr(settings, "environment", "test")
    monkeypatch.setattr(settings, "vision_provider", "mock")
    monkeypatch.setattr(
        settings, "vision_mock_detections", '[{"name":"Test dish","grams":100}]'
    )
    detections, warnings = vision_service.recognize([("image/png", b"bytes")])
    assert detections[0]["name"] == "Test dish"
    assert "mocked" in warnings[0]


def test_menu_with_no_verified_dishes_is_not_saved(monkeypatch):
    monkeypatch.setattr(
        "app.services.menu_plan_service.member",
        lambda *args: {
            "household_id": 1,
            "energy_target_kcal": 2000,
        },
    )
    monkeypatch.setattr(
        "app.services.menu_plan_service.consent_service.require", lambda *args: None
    )
    monkeypatch.setattr(
        "app.services.menu_plan_service.dish_repository.list_candidates", lambda db: []
    )
    writes = []
    monkeypatch.setattr(
        "app.services.menu_plan_service.menu_plan_repository.create",
        lambda *args: writes.append(args),
    )
    payload = MenuGenerateInput(memberId=2, startDate="2026-11-19")
    with pytest.raises(AppException) as error:
        menu_plan_service.generate(None, 1, payload)
    assert error.value.code == "CONSTRAINT_UNSATISFIABLE"
    assert writes == []


def test_external_vision_requires_consent_before_provider_call(monkeypatch):
    monkeypatch.setattr(settings, "vision_provider", "http")
    monkeypatch.setattr(
        "app.services.meal_service.consent_service.get", lambda *args: {}
    )

    def deny(*args):
        raise AppException("CONSENT_REQUIRED", "No image consent", 403)

    monkeypatch.setattr("app.services.meal_service.consent_service.require", deny)
    calls = []
    monkeypatch.setattr(
        "app.services.meal_service.vision_service.recognize",
        lambda images: calls.append(images),
    )
    with pytest.raises(AppException) as error:
        meal_service.analyze(
            None, 1, 2, [("image/png", b"bytes")], None, None, [], True
        )
    assert error.value.code == "CONSENT_REQUIRED"
    assert calls == []


def test_household_ownership_hides_other_sessions(monkeypatch):
    monkeypatch.setattr(
        "app.services.ownership.household_repository.find_owned",
        lambda db, household_id, session_id: None,
    )
    with pytest.raises(AppException) as error:
        ownership.household(None, 9, 3)
    assert error.value.status_code == 404


def test_undo_steps_default_and_bounds():
    assert UndoInput().steps == 1
    with pytest.raises(ValueError):
        UndoInput(steps=0)
    with pytest.raises(ValueError):
        UndoInput(steps=6)


@pytest.mark.parametrize("level", ["RED", "INSUFFICIENT_DATA"])
def test_assessment_explanation_calls_llm_on_every_request(monkeypatch, level):
    monkeypatch.setattr(
        "app.repositories.assessment_repository.find_owned",
        lambda *args: {"assessment_id": 4, "suitability_level": level},
    )
    calls = []

    def select(received_level, options):
        calls.append(received_level)
        return options[0]

    monkeypatch.setattr("app.services.local_explanation.select", select)
    for _ in range(2):
        result = assessment_service.explain(None, 1, 4, 80)
        assert result["generatedBy"] == "llm"
        assert result["explanation"]
    assert calls == [level, level]


def test_confirm_recalculates_missing_assessment(monkeypatch):
    meal = {"meal_id": 8, "household_id": 3, "status": "draft", "revision": 2}
    assessment = {
        "assessment_id": 9,
        "member_id": 7,
        "meal_revision": 2,
        "profile_version": 4,
        "suitability_level": "GREEN",
        "ruleset_version": "v1",
    }
    monkeypatch.setattr("app.services.meal_service.owned", lambda *args, **kwargs: meal)
    monkeypatch.setattr(
        "app.repositories.assessment_repository.list_for_meal", lambda *args: []
    )
    monkeypatch.setattr(
        "app.services.assessment_service.member",
        lambda *args: {"household_id": 3, "profile_version": 4},
    )
    monkeypatch.setattr("app.repositories.meal_repository.items", lambda *args: [])
    monkeypatch.setattr(
        "app.services.rule_engine.evaluate",
        lambda *args: {"level": "GREEN", "reasons": [], "rulesetVersion": "v1"},
    )
    saved = []
    monkeypatch.setattr(
        "app.repositories.assessment_repository.save",
        lambda *args: saved.append(args),
    )
    monkeypatch.setattr(
        "app.repositories.assessment_repository.find_for_meal_member",
        lambda *args: assessment,
    )
    monkeypatch.setattr(
        "app.repositories.meal_repository.set_member_ids", lambda *args: None
    )
    monkeypatch.setattr(
        "app.repositories.meal_repository.set_confirmation",
        lambda *args: "2026-11-20T10:00:00",
    )

    result = assessment_service.confirm(None, 1, 8, [7])
    assert saved
    assert result["journalEntries"] == [{"memberId": 7, "level": "GREEN"}]

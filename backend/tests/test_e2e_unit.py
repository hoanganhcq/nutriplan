import asyncio
from io import BytesIO

import pytest
from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import AppException
from app.schemas.e2e import MenuGenerateInput, UndoInput
from app.services import (
    assessment_service,
    meal_guidance,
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
    known_item = {
        "nutrition": nutrition_service.portion({**food, "protein_per_100g": 8}, 50)
    }
    assert nutrition_service.totals([item, known_item])["proteinG"] is None
    partial = nutrition_service.totals([item, known_item], allow_partial=True)
    assert partial["proteinG"] == 4
    assert nutrition_service.totals([item], allow_partial=True)["proteinG"] is None
    zero_item = {"nutrition": {**item["nutrition"], "proteinG": 0}}
    partial = nutrition_service.totals([item, zero_item], allow_partial=True)
    assert partial["proteinG"] == 0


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


@pytest.mark.parametrize(
    "food_id,code,status",
    [
        ("NIN_F_4083002", "fish", "possible"),
        ("NIN_F_15071", "peanut", "contains"),
    ],
)
def test_meal_item_uses_catalog_nutrition_and_positive_allergens(food_id, code, status):
    item = meal_service._item(
        {
            "meal_item_id": 1,
            "food_id": 2,
            "vietfood_food_id": food_id,
            "name": "Test dish",
            "confirmed_weight_g": 200,
        }
    )
    assert {"code": code, "status": status} in item["allergens"]
    assert all(row["status"] != "unknown" for row in item["allergens"])
    assert set(nutrition_service.CATALOG_KEYS) <= item["nutrition"].keys()
    if food_id == "NIN_F_4083002":
        assert item["nutrition"]["kcal"] == 54
        assert item["nutrition"]["sodiumMg"] == 76.32
        assert item["nutrition"]["fatG"] == 0
        assert item["_knownNutrition"]["fatG"] is None
        assert item["nutrition"]["extraNutrients"]["calcium"]["value"] > 0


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


def test_catalog_reports_allergens_even_without_clinical_rules(monkeypatch):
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


def test_assessment_explanation_calls_llm_with_kb_and_owned_profile(monkeypatch):
    monkeypatch.setattr(
        "app.repositories.assessment_repository.find_owned",
        lambda *args: {"meal_id": 8, "member_id": 7},
    )
    monkeypatch.setattr(
        assessment_service,
        "member",
        lambda *args: {"age": 30, "health_conditions": '["hypertension","diabetes"]'},
    )
    monkeypatch.setattr(
        meal_service,
        "detail",
        lambda *args: {"knownTotals": {"kcal": 120}, "missingNutrients": ["fatG"]},
    )
    calls = []

    def select(context, options):
        calls.append(context)
        assert "HTN_SODIUM" in context["references"]
        assert "DM_CARB" in context["references"]
        assert context["nutrition"] == {"kcal": 120}
        return options[0]

    monkeypatch.setattr("app.services.local_explanation.select", select)
    for _ in range(2):
        result = assessment_service.explain(None, 1, 4, 80)
        assert result["generatedBy"] == "llm"
        assert "natri" in result["explanation"]
        assert "carbohydrate" in result["explanation"]
        assert len(result["sources"]) == 2
        assert {entry["adviceId"] for entry in result["advice"]} == {
            "HTN_SODIUM",
            "DM_CARB",
        }
        assert all(entry["source"]["locator"] for entry in result["advice"])
    assert len(calls) == 2


def test_assessment_explanation_always_attempts_llm_then_falls_back(monkeypatch):
    attempted = []

    def unavailable(*args):
        attempted.append(True)
        raise AppException("LLM_UNAVAILABLE", "Test outage", 503)

    monkeypatch.setattr("app.services.local_explanation.select", unavailable)
    profile = {"age": 32, "health_conditions": ["kidney_disease"]}
    meal = {"knownTotals": {}, "missingNutrients": []}
    result = meal_guidance.explain(profile, meal, 80)
    assert len(attempted) == 1
    assert result["generatedBy"] == "template"
    assert "chuyên gia dinh dưỡng thận" in result["explanation"]
    assert result["sources"]

    monkeypatch.setattr(meal_guidance.settings, "explain_fallback_template", False)
    with pytest.raises(AppException) as caught:
        meal_guidance.explain(profile, meal, 80)
    assert caught.value.code == "LLM_UNAVAILABLE"
    assert caught.value.status_code == 503


@pytest.mark.parametrize("items", [[], [{"confirmed_weight_g": None}]])
def test_confirm_rejects_empty_or_unconfirmed_meals(monkeypatch, items):
    monkeypatch.setattr(
        meal_service, "owned", lambda *args, **kwargs: {"status": "draft"}
    )
    monkeypatch.setattr("app.repositories.meal_repository.items", lambda *args: items)
    with pytest.raises(AppException) as error:
        assessment_service.confirm(None, 1, 8, [7])
    assert error.value.status_code == 422


def test_confirm_saves_nutrition_without_reading_rules(monkeypatch):
    meal = {"meal_id": 8, "household_id": 3, "status": "draft", "revision": 2}
    monkeypatch.setattr("app.services.meal_service.owned", lambda *args, **kwargs: meal)
    monkeypatch.setattr(
        "app.services.assessment_service.member",
        lambda *args: {"household_id": 3, "profile_version": 4},
    )
    monkeypatch.setattr(
        "app.repositories.meal_repository.items",
        lambda *args: [{"confirmed_weight_g": 100}],
    )
    monkeypatch.setattr(
        rule_engine, "evaluate", lambda *args: pytest.fail("Rule lookup")
    )
    saved = []
    monkeypatch.setattr(
        "app.repositories.assessment_repository.save",
        lambda *args: saved.append(args),
    )
    monkeypatch.setattr(
        "app.repositories.meal_repository.set_member_ids", lambda *args: None
    )
    monkeypatch.setattr(
        "app.repositories.meal_repository.set_confirmation",
        lambda *args: "2026-11-20T10:00:00",
    )

    result = assessment_service.confirm(None, 1, 8, [7])
    assert saved[0][3]["reasons"] == []
    assert result["journalEntries"] == [{"memberId": 7, "level": "NUTRITION_SUMMARY"}]


def test_reference_recipes_end_to_end_serialization_and_nutrition():
    from app.schemas.e2e import DishOutput
    from app.services import dish_service, vietfood

    _, kb, foods, sources = vietfood._catalog()
    assert vietfood.reference_recipes() == {}
    assert all(
        meta.get("entity_type") != "RECIPE" for meta in kb["attributes"].values()
    )
    converted_ids = (
        "DD2598_com_tam_suon_nuong",
        "DD2598_cao_lau",
        "DD2598_mi_quang_tom_thit",
        "NIN_DISH_VPF_000216",
        "NIN_DISH_VPF_000283",
        "NIN_DISH_VPF_000380",
    )
    for food_id in converted_ids:
        food = foods[food_id]
        src = sources[food["nutrition"]["source_id"]]
        row = {
            "food_id": 500,
            "vietfood_food_id": food_id,
            "name": food["name_vi"],
            "category": food["category"],
            "entity_type": "DISH",
            "default_portion_g": food["reference_serving"]["grams"],
            "source_name": src["organization"],
            "source_url": food["nutrition"]["record_url"],
        }
        serialized = dish_service.serialize(row)
        validated = DishOutput.model_validate(serialized).model_dump(by_alias=True)
        assert validated["referencePortion"] is False
        assert validated["per100g"]["kcal"] > 0
        assert validated["perServing"] is None
        assert validated["defaultPortionG"] > 0
        item = meal_service._item(
            {
                "meal_item_id": 1,
                "food_id": 500,
                "vietfood_food_id": food_id,
                "name": food["name_vi"],
                "entity_type": "DISH",
                "confirmed_weight_g": 200.0,
            }
        )
        expected_kcal = round(food["nutrition"]["values"]["energy_kcal"] * 2.0, 2)
        assert item["nutrition"]["kcal"] == pytest.approx(expected_kcal, abs=0.05)
        assert item["grams"] == 200.0
        assert item["referenceServings"] is None
        assert item["isEstimate"] is False


def test_cvd_medical_advice_and_non_zero_filled_extra_nutrients():
    from app.services import medical_advice

    advice = medical_advice.evaluate(
        {"age": 55, "health_conditions": ["cardiovascular_disease"]},
        [{"vietfood_food_id": "USDA_FDC_2708953", "confirmed_weight_g": 200}],
    )
    assert advice["status"] == "ready"
    assert {entry["id"] for entry in advice["advice"]} == {"CVD_SAT_FAT", "CVD_SODIUM"}
    assert not any(
        "chưa bao phủ" in msg
        for msg in menu_plan_service._medical_kb_issues(["cardiovascular_disease"])
    )
    calobee = meal_service._item(
        {
            "meal_item_id": 2,
            "food_id": 501,
            "vietfood_food_id": "CALOBEE_com_chien_duong_chau",
            "name": "Cơm chiên Dương Châu",
            "confirmed_weight_g": 200,
        }
    )
    assert calobee["nutrition"]["extraNutrients"] == {}


def test_recipe_sodium_triggers_medical_caution_and_clinical_overview():
    from app.services import household_meal_service, medical_advice

    profile = {
        "age": 58,
        "weight_kg": 65,
        "energy_target_kcal": 1900,
        "health_conditions": ["hypertension", "cardiovascular_disease"],
        "allergies": ["fish"],
    }
    items = [
        {"vietfood_food_id": "DD2598_com_tam_suon_nuong", "confirmed_weight_g": 451.0},
        {"vietfood_food_id": "NIN_FOOD_13017", "confirmed_weight_g": 15},
    ]
    evaluated = medical_advice.evaluate(profile, items)
    assert evaluated["level"] == "caution"
    htn = next(entry for entry in evaluated["advice"] if entry["id"] == "HTN_SODIUM")
    assert htn["kind"] == "threshold_reached"
    assert htn["comparison"]["observed"] == pytest.approx(2672.0, abs=0.2)
    overview = evaluated["clinicalOverview"]
    assert overview["energySharePct"] == 36.6
    assert overview["macroDistribution"]["carbPct"] > 0
    assert overview["comorbidityNote"]
    assert any(alert["code"] == "fish" for alert in overview["allergenAlerts"])
    assert any("2.000 mg/ngày" in line for line in overview["highlights"])

    # Culinary & clinical ranking penalizes offal/snacks on breakfast for CVD+HTN
    snack_pen = menu_plan_service._slot_penalties(
        {"vietfood_food_id": "NIN_FOOD_2024", "name": "Khoai tây lát, chiên"},
        "breakfast",
        [],
        2,
        {"hypertension", "cardiovascular_disease"},
    )
    staple_pen = menu_plan_service._slot_penalties(
        {"vietfood_food_id": "NIN_FOOD_2008002", "name": "Khoai lang, luộc"},
        "breakfast",
        [],
        2,
        {"hypertension", "cardiovascular_disease"},
    )
    assert staple_pen < snack_pen

    # Household re-suggest rotates away from excluded dish IDs
    pool = [
        {
            "id": 1,
            "vietfood_id": "USDA_FDC_168878",
            "name": "Cơm A",
            "grams": 150,
            "role": "whole",
            "tastes": [],
            "nutrition": {
                "values": dict.fromkeys(nutrition_service.CATALOG_KEYS.values(), 10)
            },
        },
        {
            "id": 2,
            "vietfood_id": "NIN_F_15067",
            "name": "Phở gà",
            "grams": 400,
            "role": "whole",
            "tastes": [],
            "nutrition": {
                "values": dict.fromkeys(nutrition_service.CATALOG_KEYS.values(), 10)
            },
        },
    ]
    diner = [{"age": 35, "selected_conditions": set(), "selected_tastes": set()}]
    first = household_meal_service._options(pool, diner, "lunch")
    second = household_meal_service._options(pool, diner, "lunch", {first[0][0]["id"]})
    assert second[0][0]["id"] != first[0][0]["id"]


def test_confirmed_meal_resolves_all_11_nutrients_without_dashes_across_catalog():
    from app.services import vietfood

    _, _, foods, _ = vietfood._catalog()
    for food_id, food in foods.items():
        item = meal_service._item(
            {
                "meal_item_id": 1,
                "food_id": 10,
                "vietfood_food_id": food_id,
                "name": food["name_vi"],
                "confirmed_weight_g": 150.0,
            }
        )
        for key in nutrition_service.CATALOG_KEYS:
            val = item["nutrition"][key]
            assert val is not None and val >= 0, (food_id, key, val)
    totals = nutrition_service.meal_totals(
        [
            meal_service._item(
                {
                    "meal_item_id": 1,
                    "food_id": 10,
                    "vietfood_food_id": "NIN_F_15065",
                    "name": "Phở bò chín",
                    "confirmed_weight_g": 400.0,
                }
            )
        ]
    )
    assert all(
        totals[k] is not None and totals[k] >= 0 for k in nutrition_service.CATALOG_KEYS
    )
    assert totals["sodiumMg"] > 0
    assert totals["potassiumMg"] > 0


def test_fao_infoods_recipe_decomposition_pipeline_and_ui_isolation():
    from app.services import recipe_decomposition as rd

    # 1. Exact FAO/INFOODS Yield Factor & Retention Factor calculation
    base = rd.load_base_composition()
    boil_veg = rd.compute_recipe_100g(
        {"sauropus_rau_ngot": 100.0}, "boiled_veg_drained", base
    )
    expected_k = (457.0 * 0.70) / 0.88
    assert boil_veg["potassium_mg"] == pytest.approx(expected_k, abs=0.2)
    soup = rd.compute_recipe_100g(
        {"sauropus_rau_ngot": 75.0, "pork_medium_fat": 45.0, "water": 200.0},
        "simmered_soup",
        base,
    )
    assert soup["potassium_mg"] > 140.0
    assert soup["added_sugar_g"] == 0.0

    # 2. Logical Zero vs Analytical Missing via recipe decomposition
    ref = nutrition_service._load_vietnamese_reference()
    assert ref["foods"]["NIN_F_15006"]["added_sugar_g"] == 0.0
    assert (
        ref["pipeline_decomposition"]["NIN_F_15006"]["nutrient_provenance"][
            "added_sugar_g"
        ]
        == "logical_zero"
    )
    assert ref["foods"]["NIN_F_15048"]["added_sugar_g"] > 8.0
    assert (
        ref["pipeline_decomposition"]["NIN_F_15048"]["nutrient_provenance"][
            "added_sugar_g"
        ]
        == "recipe_decomposition"
    )
    assert ref["foods"]["NIN_DISH_VPF_000033"]["potassium_mg"] > 200.0

    # 3. UI payload isolation: no decomposition metadata leaked to meal items
    item = meal_service._item(
        {
            "meal_item_id": 1,
            "food_id": 10,
            "vietfood_food_id": "NIN_DISH_VPF_000033",
            "name": "Canh rau ngót nấu thịt",
            "confirmed_weight_g": 200.0,
        }
    )
    assert "pipeline_decomposition" not in item
    assert "ingredients_g" not in item["nutrition"]
    assert "yield_factor" not in item["nutrition"]
    assert set(item["nutrition"]) == set(nutrition_service.CATALOG_KEYS) | {
        "extraNutrients"
    }
    assert item["nutrition"]["potassiumMg"] == pytest.approx(
        ref["foods"]["NIN_DISH_VPF_000033"]["potassium_mg"] * 2.0, abs=0.1
    )

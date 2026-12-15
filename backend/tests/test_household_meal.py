import json

import pytest

from app.core.exceptions import AppException
from app.schemas.e2e import HouseholdMealInput
from app.services import household_meal_service, local_explanation, vietfood


def test_local_choice_rejects_id_outside_catalog(monkeypatch):
    monkeypatch.setattr(
        local_explanation,
        "request",
        lambda *args, **kwargs: {
            "choices": [{"message": {"content": json.dumps({"id": "foreign-id"})}}],
        },
    )
    with pytest.raises(AppException) as caught:
        local_explanation.select({}, ["HTN_SODIUM"])
    assert caught.value.code == "LLM_UNAVAILABLE"


def test_candidate_filter_distinguishes_allergy_uncertainty_and_plain_recipe():
    profile = {"selected_allergies": {"peanut"}, "texture_requirements": "soft"}
    for status in ("unknown", "possible", "contains"):
        assert not household_meal_service._allowed(
            profile, {"texture": "soft", "allergens": {"peanut": status}}, {"peanut"}
        )
    assert household_meal_service._allowed(
        profile,
        {"texture": "soft", "allergens": {"peanut": "absent_in_recipe"}},
        {"peanut"},
    )


def test_household_menu_protects_membership_before_llm(monkeypatch):
    monkeypatch.setattr(
        household_meal_service.consent_service, "require", lambda *args: None
    )
    monkeypatch.setattr(
        household_meal_service, "member", lambda *args: {"household_id": 2}
    )
    monkeypatch.setattr(
        local_explanation, "select_menu", lambda *args: pytest.fail("LLM call")
    )
    with pytest.raises(AppException) as caught:
        household_meal_service.suggest(
            None,
            1,
            HouseholdMealInput(
                householdId=1,
                mealType="lunch",
                members=[{"memberId": 3}],
            ),
        )
    assert caught.value.status_code == 404


def test_catalog_soup_roles_and_actual_nutrients():
    _, kb, foods, _ = vietfood._catalog()
    canh = next(
        entry for entry in kb["mapping"]["entries"] if entry["model_label"] == "Canh"
    )
    variants = [foods[food_id] for food_id in canh["candidate_food_ids"]]
    assert {dish["name_vi"] for dish in variants} >= {
        "Canh cua rau đay mồng tơi",
        "Canh chua cá lóc",
        "Canh rau ngót nấu thịt",
    }
    reference = foods["NIN_DISH_VPF_000033"]["nutrition"]
    assert reference["values"]["energy_kcal"] == pytest.approx(114 * 100 / 67)
    assert reference["values"]["potassium_mg"] is None
    assert reference["extra_values"]["calcium"] > 0


def test_taste_weight_and_muted_conflict_for_conditions():
    base_values = {
        "energy_kcal": 140.0,
        "protein_g": 12.0,
        "carb_g": 10.0,
        "fat_g": 5.0,
        "sat_fat_g": 1.0,
        "sugar_g": 1.0,
        "added_sugar_g": 0.0,
        "fiber_g": 2.0,
        "sodium_mg": 80.0,
        "potassium_mg": 200.0,
        "phosphorus_mg": 120.0,
    }
    plain = {
        "id": 1,
        "vietfood_id": "X1",
        "name": "Món nhạt",
        "grams": 150.0,
        "role": "whole",
        "tastes": [],
        "nutrition": {"values": base_values},
    }
    sour = {
        **plain,
        "id": 2,
        "vietfood_id": "X2",
        "name": "Canh chua",
        "tastes": ["sour"],
    }
    diner = {
        "age": 35,
        "selected_conditions": set(),
        "selected_tastes": {"sour"},
        "energy_target_kcal": 2000,
    }
    options = household_meal_service._options([plain, sour], [diner], "lunch")
    assert options[0][0]["id"] == 2

    htn_salty = {
        "age": 55,
        "selected_conditions": {"hypertension"},
        "selected_tastes": {"salty"},
    }
    assert household_meal_service._muted_tastes(htn_salty) == {"salty"}
    assert (
        household_meal_service._taste_weights(htn_salty)["salty"]
        == household_meal_service.MUTED_TASTE_WEIGHT
    )


def test_snack_target_portion_caps_and_reasons():
    profile = {
        "member_id": 1,
        "age": 48,
        "selected_conditions": {"hypertension"},
        "selected_allergies": {"peanut"},
        "selected_tastes": {"sour"},
        "energy_target_kcal": 2000,
        "texture_requirements": "normal",
    }
    assert household_meal_service._meal_target(profile, "snack") == 200.0
    soup = {
        "id": 10,
        "name": "Canh chua cá",
        "grams": 300.0,
        "role": "vegetable",
        "tastes": ["sour"],
        "nutrition": {"values": {"energy_kcal": 35.0}},
    }
    rice = {
        "id": 11,
        "name": "Cơm trắng",
        "grams": 160.0,
        "role": "staple",
        "tastes": [],
        "nutrition": {"values": {"energy_kcal": 130.0}},
    }
    grams = household_meal_service._scaled_grams([rice, soup], 800.0)
    assert grams[1] <= household_meal_service.SOUP_CAP_G

    reasons = household_meal_service._reasons(
        profile,
        [rice, soup],
        {"kcal": 780.0, "sodiumMg": 250.0},
        set(),
        "lunch",
        800.0,
    )
    joined = " ".join(reasons)
    assert "800 kcal" in joined
    assert "Chua" in joined
    assert "Tăng huyết áp" in joined
    assert "đậu phộng" in joined

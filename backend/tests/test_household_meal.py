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

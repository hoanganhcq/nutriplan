import json
import random
from datetime import date

import pytest

from app.main import app
from app.schemas.e2e import MenuGenerateInput, MenuRegenerateInput
from app.services import menu_plan_service


def test_menu_generate_accepts_one_day_with_explicit_energy():
    payload = MenuGenerateInput(
        memberId=3,
        days=1,
        energyGoalKcal=2100,
        startDate="2026-11-19",
        mealsPerDay=["breakfast", "lunch", "dinner"],
        seed=17,
    )
    assert payload.days == 1
    assert payload.energy_goal_kcal == 2100
    assert payload.meal_types == ["breakfast", "lunch", "dinner"]
    assert payload.seed == 17


def test_regenerate_requires_scope_arguments():
    with pytest.raises(ValueError):
        MenuRegenerateInput(scope="meal")
    payload = MenuRegenerateInput(scope="meal", date="2026-11-19", mealType="dinner")
    assert payload.date == date(2026, 11, 19)


def test_day_validation_enforces_enabled_sourced_health_rules():
    profile = {"health_conditions": json.dumps(["hypertension"]), "allergies": "[]"}
    dish = {
        "menu_item_id": 1,
        "food_id": 9,
        "meal_type": "dinner",
        "portion_g": 100,
        "kcal_per_100g": 120,
        "protein_per_100g": 5,
        "carb_per_100g": 15,
        "fat_per_100g": 4,
        "source_name": "Test dataset",
        "source_url": "https://example.test/nutrition",
        "sodium_mg_per_100g": 1465,
    }
    rules = [
        {
            "rule_id": "rule_htn_sodium_meal",
            "condition_name": "HTN",
            "nutrient": "sodium_mg",
            "scope": "meal",
            "operator": "lte",
            "threshold": 800,
            "unit": "mg",
            "version": "2026.11.1",
            "source_org": "Health organization",
            "source_title": "Sourced guidance",
            "source_year": 2026,
            "source_applicability": "Adults",
            "source_updated_at": date(2026, 11, 1),
            "source_url": "https://example.test/rule",
        }
    ]

    violations, version = menu_plan_service._validate_day(
        None, profile, [dish], date(2026, 11, 19), rules
    )
    assert version == "2026.11.1"
    assert violations[0]["ruleId"] == "rule_htn_sodium_meal"
    assert violations[0]["type"] == "health_rule"


def test_menu_pdf_export_is_a_pdf():
    content = menu_plan_service._pdf_export(
        ["NutriPlan", "Menu for 2026-11-19"], "large"
    )
    assert content.startswith(b"%PDF-1.4")
    assert content.endswith(b"%%EOF\n")


def test_openapi_exposes_menu_plan_workflow():
    paths = app.openapi()["paths"]
    expected = {
        "/menu-plans": {"get"},
        "/menu-plans/generate": {"post"},
        "/menu-plans/{planId}": {"get", "delete"},
        "/menu-plans/{planId}/items/{itemId}/alternatives": {"get"},
        "/menu-plans/{planId}/items/{itemId}": {"patch"},
        "/menu-plans/{planId}/items/{itemId}/lock": {"put"},
        "/menu-plans/{planId}/regenerate": {"post"},
        "/menu-plans/{planId}/undo": {"post"},
        "/menu-plans/{planId}/validate": {"post"},
        "/menu-plans/{planId}/export": {"get"},
    }
    for path, methods in expected.items():
        assert methods <= paths[path].keys()


@pytest.mark.parametrize("days", [0, 2, 3])
def test_new_menu_plans_are_limited_to_one_day(days):
    with pytest.raises(ValueError):
        MenuGenerateInput(memberId=3, days=days, startDate="2026-12-06")


@pytest.mark.parametrize("energy", [0, -1, 10001, float("nan"), float("inf")])
def test_daily_energy_must_be_finite_and_positive(energy):
    with pytest.raises(ValueError):
        MenuGenerateInput(memberId=3, startDate="2026-12-06", energyGoalKcal=energy)


def _dish(food_id, kcal=200):
    return {
        "food_id": food_id,
        "name": f"Test dish {food_id}",
        "category": "test-meal",
        "default_portion_g": 300,
        "kcal_per_100g": kcal,
        "protein_per_100g": 10,
        "carb_per_100g": 20,
        "fat_per_100g": 5,
        "source_name": "Test dataset",
        "source_url": "https://example.test/nutrition",
    }


def test_daily_search_calculates_grams_instead_of_using_default_portions():
    profile = {"health_conditions": '["diabetes"]', "allergies": "[]"}
    dishes = [_dish(1), _dish(2, 220), _dish(3, 240)]
    selected, _ = menu_plan_service._search_day(
        None,
        profile,
        date(2026, 12, 6),
        1,
        ["breakfast", "lunch", "dinner"],
        dishes,
        [],
        set(),
        set(),
        2100,
        [],
        random.Random(17),
    )
    assert selected is not None
    assert len({item["food_id"] for item in selected}) == 3
    assert all(item["portion_g"] > 0 for item in selected)
    assert any(item["portion_g"] != item["default_portion_g"] for item in selected)
    assert menu_plan_service._nutrition_totals(selected)["energyKcal"] == pytest.approx(
        2100, abs=1
    )
    validation = menu_plan_service._validate_plan(
        None, profile, selected, date(2026, 12, 6), 1, []
    )
    assert validation["hardConstraintsPassed"] is False
    assert validation["assessmentStatus"] == "INSUFFICIENT_DATA"
    assert menu_plan_service._can_use_validation(validation, "draft")
    assert not menu_plan_service._can_use_validation(validation, "verified")


def test_planning_never_ignores_allergy_or_missing_food_sources():
    dish = _dish(1)
    profile = {"allergies": '["peanut"]'}
    assert menu_plan_service._food_issues(profile, dish)
    dish.update(allergen_verified=True, allergen_codes='["peanut"]')
    assert menu_plan_service._food_issues(profile, dish)
    dish["allergen_codes"] = "[]"
    assert menu_plan_service._food_issues(profile, dish) == []
    dish["source_url"] = None
    assert menu_plan_service._food_issues(profile, dish)


@pytest.mark.parametrize(
    ("recipe_status", "allowed"),
    [
        ("absent_in_recipe", True),
        ("unknown", False),
        ("possible", False),
        ("contains", False),
        (None, False),
    ],
)
def test_vietfood_daily_menu_requires_recipe_evidence_for_each_profile_allergy(
    monkeypatch, recipe_status, allowed
):
    dish = _dish(1) | {"vietfood_food_id": "catalog-dish", "allergen_verified": False}
    profile = {"allergies": '["peanut", "milk"]'}
    statuses = {"peanut": "absent_in_recipe"}
    if recipe_status is not None:
        statuses["milk"] = recipe_status
    monkeypatch.setattr(
        menu_plan_service.vietfood, "allergen_statuses", lambda _: statuses
    )
    assert (not menu_plan_service._food_issues(profile, dish)) is allowed


def test_draft_mode_still_blocks_real_health_rule_violations():
    validation = {
        "hardConstraintsPassed": False,
        "violations": [{"type": "health_rule", "message": "Test constraint"}],
    }
    assert not menu_plan_service._can_use_validation(validation, "draft")


def test_saved_daily_energy_does_not_follow_later_profile_edits():
    plan = {"generation_json": '{"energyGoalKcal":2100}'}
    assert menu_plan_service._plan_goal(plan, {"energy_target_kcal": 2500}) == 2100


def test_seed_health_rules_cover_general_and_all_conditions_with_one_version():
    from app.db.health_rules import REQUIRED_ENABLED_SOURCE_KEYS, load_seed_rules

    rules = load_seed_rules()
    enabled = [rule for rule in rules if rule.get("enabled")]
    assert enabled
    assert len({rule["version"] for rule in enabled}) == 1
    conditions = {rule["condition"].casefold() for rule in enabled}
    assert {"general", "htn", "cvd", "t2d", "ckd"} <= conditions
    for rule in enabled:
        source = rule.get("source") or {}
        assert all(source.get(key) for key in REQUIRED_ENABLED_SOURCE_KEYS)


def test_select_menu_prefers_complete_nutrient_candidates_for_enabled_rules():
    profile = {"health_conditions": "[]", "allergies": "[]"}
    rules = [
        {
            "rule_id": "rule_general_sodium_day",
            "condition_name": "general",
            "nutrient": "sodium_mg",
            "scope": "day",
            "operator": "lte",
            "threshold": 2000,
            "unit": "mg",
            "version": "2026.12.1",
            "source_org": "WHO",
            "source_title": "Sodium reduction",
            "source_year": 2025,
            "source_applicability": "Adults",
            "source_updated_at": date(2026, 12, 10),
            "source_url": "https://www.who.int/news-room/fact-sheets/detail/sodium-reduction",
        }
    ]
    incomplete = [_dish(i, kcal=160) | {"default_portion_g": 150} for i in range(1, 5)]
    complete = [
        _dish(i, kcal=120 + (i % 5) * 15)
        | {"default_portion_g": 150, "sodium_mg_per_100g": 80}
        for i in range(10, 22)
    ]
    selected = menu_plan_service._select_menu(
        None,
        profile,
        date(2026, 12, 16),
        ["breakfast", "lunch", "dinner"],
        incomplete + complete,
        2000,
        rules,
        set(),
        random.Random(17),
        "draft",
    )
    validation = menu_plan_service._validate_plan(
        None, profile, selected, date(2026, 12, 16), 1, rules, 2000
    )
    assert validation["hardConstraintsPassed"] is True
    assert validation["assessmentStatus"] == "ASSESSED"


def test_global_min_fallback_optimizer_minimizes_allergen_medical_and_kcal_globally():
    from app.services import menu_fallback_optimizer as opt

    # 1. Simplex LP finds exact global minimum under competing medical + kcal targets
    high_na = _dish(1, kcal=200) | {"sodium_mg_per_100g": 300, "default_portion_g": 150}
    low_na = _dish(2, kcal=200) | {"sodium_mg_per_100g": 40, "default_portion_g": 150}
    dinner_d = _dish(3, kcal=150) | {"sodium_mg_per_100g": 50, "default_portion_g": 150}
    rules = [
        {
            "rule_id": "na_day",
            "condition_name": "HTN",
            "nutrient": "sodium_mg",
            "scope": "day",
            "operator": "lte",
            "threshold": 700,
            "severity_when_violated": "RED",
        }
    ]
    slots = [("breakfast", high_na), ("lunch", low_na), ("dinner", dinner_d)]
    targets = {"breakfast": 350.0, "lunch": 400.0, "dinner": 250.0}
    grams, med_err, kcal_err = opt.solve_portions_exact_lp(
        slots, 1000.0, targets, rules
    )
    # Sodium must respect <= 700 mg (0 medical error) while hitting 1000 kcal exactly
    total_na = sum(
        d["sodium_mg_per_100g"] * g / 100 for (_, d), g in zip(slots, grams)
    )
    total_kcal = sum(d["kcal_per_100g"] * g / 100 for (_, d), g in zip(slots, grams))
    assert med_err == 0.0
    assert total_na <= 700.1
    assert total_kcal == pytest.approx(1000.0, abs=1.0)
    assert kcal_err < 0.05

    # 2. Hierarchical search prefers absent_in_recipe over unknown/possible/contains
    safe_dishes = [
        _dish(i, kcal=160 + i * 5)
        | {
            "sodium_mg_per_100g": 60,
            "allergen_codes": "[]",
            "allergen_verified": True,
            "default_portion_g": 180,
        }
        for i in range(10, 18)
    ]
    peanut_dish = _dish(99, kcal=250) | {
        "sodium_mg_per_100g": 10,
        "allergen_codes": '["peanut"]',
        "allergen_verified": True,
        "default_portion_g": 180,
    }
    profile = {
        "health_conditions": '["hypertension"]',
        "allergies": '["peanut"]',
        "texture_requirements": "normal",
    }
    selected, diag = opt.optimize_fallback_menu(
        profile,
        date(2026, 12, 17),
        ["breakfast", "lunch", "dinner"],
        [peanut_dish, *safe_dishes],
        1800.0,
        rules,
        set(),
        {"peanut"},
    )
    assert selected
    assert all(item["food_id"] != 99 for item in selected)
    assert diag["allergenError"] == 0.0
    assert diag["medicalError"] == 0.0
    assert diag["kcalErrorPct"] <= 1.0


def test_menu_draft_falls_back_gracefully_with_exact_allergen_caution(monkeypatch):
    from app.schemas.e2e import MenuGenerateInput

    profile = {
        "household_id": 1,
        "name": "Người thử",
        "health_conditions": '["hypertension","diabetes"]',
        "allergies": '["peanut","fish"]',
        "texture_requirements": "other",
        "energy_target_kcal": 1800,
        "profile_version": 1,
    }
    catalog = [
        _dish(i, kcal=150 + i * 10)
        | {
            "sodium_mg_per_100g": 70,
            "carb_per_100g": 20,
            "protein_per_100g": 10,
            "fat_per_100g": 4,
            "allergen_codes": "[]",
            "allergen_verified": True,
            "default_portion_g": 160,
            "texture": "normal",
        }
        for i in range(1, 10)
    ]
    monkeypatch.setattr(menu_plan_service, "member", lambda *args: profile)
    monkeypatch.setattr(
        menu_plan_service.consent_service, "require", lambda *args: None
    )
    monkeypatch.setattr(
        menu_plan_service.dish_repository, "list_candidates", lambda _db: catalog
    )
    monkeypatch.setattr(
        menu_plan_service.rule_repository, "enabled_rules", lambda _db: []
    )
    payload = MenuGenerateInput(
        memberId=1,
        startDate="2026-12-17",
        energyGoalKcal=1800,
        planningMode="draft",
    )
    result = menu_plan_service.draft(None, 1, payload)["data"]
    assert result["validation"]["fallbackUsed"] is True
    assert result["validation"]["allergenCaution"] == (
        "Thành phần hoặc nguyên liệu chế biến có thể chứa thành phần dị ứng. "
        "Vui lòng kiểm tra trước khi sử dụng"
    )
    assert result["days"][0]["dayTotals"]["energyKcal"] == pytest.approx(
        1800.0, abs=2.0
    )

"""Deterministic local-data unit & property-based audit tests (Phase 2).

Covers hand-verified KB nutrition math, all 57 supported Vision class mappings,
T4 hard menu constraints (allergens, clinical rules, soup <= 450g, no lunch-dinner
repeats, household conflicts), guardrails, PII stripping, and secret redaction.
"""

from __future__ import annotations

import json
import math
import random
from datetime import date
from pathlib import Path

import pytest

from app.core.llm_privacy import private_context, redact_secrets
from app.db.health_rules import load_seed_rules
from app.services import (
    household_meal_service,
    llm_guardrails,
    menu_plan_service,
    nutrition_service,
    vietfood,
)

ALL_ALLERGENS = (
    "milk",
    "egg",
    "peanut",
    "tree_nut",
    "soy",
    "wheat",
    "fish",
    "shellfish",
)
ALL_CONDITIONS = (
    "hypertension",
    "diabetes",
    "kidney_disease",
    "cardiovascular_disease",
)
SOUP_WORDS = ("canh", "súp", "sup ", "lẩu", "cháo")


def _enabled_seed_rules_for_validation() -> list[dict]:
    """Convert rules.seed.json into the row dict shape expected by _validate_day."""
    rows = []
    for r in load_seed_rules():
        if not r.get("enabled"):
            continue
        src = r["source"]
        rows.append(
            {
                "rule_id": r["ruleId"],
                "condition_name": r["condition"],
                "nutrient": r["nutrient"],
                "scope": r["scope"],
                "operator": r["operator"],
                "threshold": r["threshold"],
                "unit": r["unit"],
                "severity_when_violated": r["severityWhenViolated"],
                "enabled": True,
                "version": r["version"],
                "source_org": src["org"],
                "source_title": src["title"],
                "source_year": src["year"],
                "source_applicability": src["applicability"],
                "source_url": src["url"],
                "source_updated_at": date.fromisoformat(src["updatedAt"]),
                "rationale": r.get("rationale"),
                "change_log": "[]",
            }
        )
    return rows


def _local_catalog_dishes() -> list[dict]:
    """Build DISH candidate rows directly from local VietFood KB (no DB needed)."""
    _, kb, foods, sources = vietfood._catalog()
    attrs = kb["attributes"]
    rows = []
    for idx, (fid, food) in enumerate(foods.items(), 1):
        meta = attrs.get(fid, {})
        if meta.get("entity_type") != "DISH":
            continue
        vals = food["nutrition"]["values"]
        if any(
            vals.get(k) is None
            for k in ("energy_kcal", "protein_g", "carb_g", "fat_g")
        ):
            continue
        if vals["energy_kcal"] <= 0:
            continue
        src = sources[food["nutrition"]["source_id"]]
        rows.append(
            {
                "food_id": idx,
                "vietfood_food_id": fid,
                "name": food["name_vi"],
                "category": food["category"],
                "entity_type": "DISH",
                "kcal_per_100g": vals["energy_kcal"],
                "protein_per_100g": vals["protein_g"],
                "carb_per_100g": vals["carb_g"],
                "fat_per_100g": vals["fat_g"],
                "sugar_per_100g": vals.get("sugar_g"),
                "fiber_per_100g": vals.get("fiber_g"),
                "sodium_mg_per_100g": vals.get("sodium_mg"),
                "potassium_mg_per_100g": vals.get("potassium_mg"),
                "phosphorus_mg_per_100g": vals.get("phosphorus_mg"),
                "default_portion_g": food["reference_serving"]["grams"],
                "source_name": src["organization"],
                "source_url": src["url"],
                "allergen_codes": "[]",
                "allergen_verified": False,
                "texture": meta.get("texture", "normal"),
                "cooking_effort": "medium",
            }
        )
    return rows


# ---------------------------------------------------------------------------
# 1. Hand-calculated nutrition & missing-value invariants on real KB data
# ---------------------------------------------------------------------------
def test_hand_verified_kb_nutrition_math_and_missing_not_zero():
    _, _, foods, _ = vietfood._catalog()
    rice = foods["USDA_FDC_168878"]  # Cơm trắng: 130 kcal / 100g
    assert rice["nutrition"]["values"]["energy_kcal"] == pytest.approx(130.0)

    # 250g rice => 325.0 kcal exact
    res_single = nutrition_service.calculate(
        [{"vietfood_food_id": "USDA_FDC_168878", "confirmed_weight_g": 250.0}]
    )
    by_key = {m["key"]: m for m in res_single}
    assert by_key["kcal"]["value"] == pytest.approx(325.0, abs=0.05)
    assert by_key["proteinG"]["value"] == pytest.approx(
        rice["nutrition"]["values"]["protein_g"] * 2.5, abs=0.05
    )

    # Mix a dish WITH sodium and a dish WITHOUT sodium (Xôi đỗ xanh NIN_F_15069)
    assert foods["NIN_F_15069"]["nutrition"]["values"]["sodium_mg"] is None
    res_mixed = nutrition_service.calculate(
        [
            {"vietfood_food_id": "USDA_FDC_168878", "confirmed_weight_g": 200.0},
            {"vietfood_food_id": "NIN_F_15069", "confirmed_weight_g": 150.0},
        ]
    )
    mixed_by_key = {m["key"]: m for m in res_mixed}
    # Missing sodium must NOT be silently treated as 0
    assert mixed_by_key["sodiumMg"]["value"] is None
    assert mixed_by_key["sodiumMg"]["knownItems"] == 1
    assert mixed_by_key["kcal"]["value"] is not None
    expected_kcal = (
        rice["nutrition"]["values"]["energy_kcal"] * 2.0
        + foods["NIN_F_15069"]["nutrition"]["values"]["energy_kcal"] * 1.5
    )
    assert mixed_by_key["kcal"]["value"] == pytest.approx(expected_kcal, abs=0.1)


def test_reference_recipe_serving_arithmetic():
    _, kb, foods, _ = vietfood._catalog()
    assert vietfood.reference_recipes() == {}
    assert all(m.get("entity_type") != "RECIPE" for m in kb["attributes"].values())
    com_tam = foods["DD2598_com_tam_suon_nuong"]
    assert com_tam["nutrition"]["basis_g"] == 100
    expected = com_tam["nutrition"]["values"]["energy_kcal"] * 451.0 * 1.5 / 100.0
    res = nutrition_service.calculate(
        [{"vietfood_food_id": "DD2598_com_tam_suon_nuong", "confirmed_weight_g": 676.5}]
    )
    by_key = {m["key"]: m for m in res}
    assert by_key["kcal"]["value"] == pytest.approx(expected, abs=0.2)


def test_macro_energy_consistency_across_entire_kb():
    _, _, foods, _ = vietfood._catalog()
    for fid, food in foods.items():
        v = food["nutrition"]["values"]
        kcal, p, c, fat = (
            v.get("energy_kcal"),
            v.get("protein_g"),
            v.get("carb_g"),
            v.get("fat_g"),
        )
        if None not in (kcal, p, c, fat) and kcal > 0:
            est = 4 * p + 4 * c + 9 * fat
            assert not (abs(kcal - est) > 45 and abs(kcal - est) / kcal > 0.25), fid
            assert math.isfinite(kcal) and kcal >= 0


# ---------------------------------------------------------------------------
# 2. All 57 supported Vision classes -> KB mapping invariants
# ---------------------------------------------------------------------------
def test_all_57_supported_vision_classes_map_cleanly_to_valid_kb_dishes():
    root = Path(__file__).resolve().parents[2]
    cfg = json.loads(
        (root / "ai/models/vietfood/config.json").read_text(encoding="utf-8")
    )
    supported_ids = set(cfg["recognition"]["supported_class_ids"])
    assert len(supported_ids) == 57

    _, kb, foods, _ = vietfood._catalog()
    recipes = kb["recipes"]
    supported_entries = [
        e for e in kb["mapping"]["entries"] if e.get("supported_output")
    ]
    assert {e["dataset_class_id"] for e in supported_entries} == supported_ids

    for entry in supported_entries:
        cids = entry.get("candidate_food_ids") or []
        assert cids, f"Class {entry['dataset_class_id']} ({entry['name_vi']}) unmapped"
        label_l = entry["name_vi"].lower()
        for cid in cids:
            assert cid in foods, f"Unknown food_id {cid} for {entry['name_vi']}"
            food = foods[cid]
            e100 = food["nutrition"]["values"].get("energy_kcal")
            erec = recipes.get(cid, {}).get("values", {}).get("energy_kcal")
            assert (e100 or 0) > 0 or (erec or 0) > 0, f"No kcal for {cid}"
            name_l = food["name_vi"].lower()
            if label_l == "cá":
                assert not name_l.startswith("cà") and "cà " not in name_l, cid
            if label_l == "ốc":
                assert "óc " not in name_l, cid


# ---------------------------------------------------------------------------
# 3. T4 Hard-Constraint Property Tests (Daily 1-Day + Household Meal)
# ---------------------------------------------------------------------------
def test_t4_property_matrix_daily_menu_hard_constraints():
    all_dishes = _local_catalog_dishes()
    rules = _enabled_seed_rules_for_validation()
    rng = random.Random(2026)

    cases = [
        ([], [alg], "normal", 1900) for alg in ALL_ALLERGENS
    ] + [
        ([cond], [], "normal", 2000) for cond in ALL_CONDITIONS
    ] + [
        (["diabetes", "kidney_disease"], ["peanut"], "normal", 1900),
        (["hypertension", "cardiovascular_disease"], ["fish"], "normal", 2000),
        (["hypertension", "diabetes"], ["peanut", "fish"], "normal", 2000),
        (list(ALL_CONDITIONS), [], "normal", 1850),
        ([], list(ALL_ALLERGENS), "normal", 2000),
        (["hypertension"], list(ALL_ALLERGENS), "normal", 1900),
        (["kidney_disease"], list(ALL_ALLERGENS), "normal", 1850),
    ]
    for _ in range(15):
        conds = sorted(rng.sample(ALL_CONDITIONS, rng.choice([0, 1, 2])))
        algs = sorted(rng.sample(ALL_ALLERGENS, rng.choice([0, 1, 2])))
        cases.append((conds, algs, "normal", rng.choice([1600, 1800, 2000, 2200])))

    for idx, (conds, algs, texture, kcal) in enumerate(cases):
        profile = {
            "health_conditions": json.dumps(conds),
            "allergies": json.dumps(algs),
            "texture_requirements": texture,
            "profile_version": 1,
        }
        candidates = [
            row
            for row in all_dishes
            if not menu_plan_service._food_issues(profile, row)
        ]
        assert candidates, f"Expected candidates for case {idx}: {conds}, {algs}"
        selected = menu_plan_service._select_menu(
            None,
            profile,
            date(2026, 12, 16),
            ["breakfast", "lunch", "dinner"],
            candidates,
            float(kcal),
            rules,
            set(),
            random.Random(1000 + idx),
            "draft",
        )
        # 1. Zero allergen leakage
        for item in selected:
            statuses = vietfood.allergen_statuses(item["vietfood_food_id"])
            for alg in algs:
                assert statuses.get(alg) == "absent_in_recipe", (
                    f"Allergen leak {alg} in {item['name']}"
                )
        # 2. Clinical health rules satisfied (exclude medical_kb draft disclaimer)
        val = menu_plan_service._validate_plan(
            None, profile, selected, date(2026, 12, 16), 1, rules, float(kcal)
        )
        hard_viols = [v for v in val["violations"] if v["type"] != "medical_kb"]
        assert not hard_viols, f"Case {idx} ({conds}/{algs}) violations: {hard_viols}"
        # 3. Calorie within +-5%
        tot_kcal = menu_plan_service._nutrition_totals(selected)["energyKcal"]
        assert abs(tot_kcal - kcal) <= kcal * 0.05 + 2
        # 4. Soup cap <= 450g
        for item in selected:
            if any(w in item["name"].lower() for w in SOUP_WORDS):
                assert float(item["portion_g"]) <= 450.0, (
                    f"Soup {item['name']} exceeded 450g: {item['portion_g']}"
                )
        # 5. No duplicate dishes between lunch and dinner
        lunch_ids = {i["food_id"] for i in selected if i["meal_type"] == "lunch"}
        dinner_ids = {i["food_id"] for i in selected if i["meal_type"] == "dinner"}
        assert not (lunch_ids & dinner_ids), (
            f"Case {idx} repeated dish between lunch & dinner"
        )


def test_t4_household_soup_cap_and_infeasible_rejection():
    _, kb, foods, _ = vietfood._catalog()
    # Explicitly test high-reference soup (714g Canh chua ca dieu hong)
    # and medium-density soup (Canh kho qua nhoi thit > 60 kcal/100g)
    soup_big = {
        "id": 1,
        "vietfood_id": "CALOBEE_canh_chua_ca",
        "name": foods["CALOBEE_canh_chua_ca"]["name_vi"],
        "grams": foods["CALOBEE_canh_chua_ca"]["reference_serving"]["grams"],
        "role": "vegetable",
        "tastes": ["sour"],
        "nutrition": foods["CALOBEE_canh_chua_ca"]["nutrition"],
    }
    soup_dense = {
        "id": 2,
        "vietfood_id": "DD2598_canh_kho_qua_nhoi_thit",
        "name": foods["DD2598_canh_kho_qua_nhoi_thit"]["name_vi"],
        "grams": foods["DD2598_canh_kho_qua_nhoi_thit"]["reference_serving"]["grams"],
        "role": "vegetable",
        "tastes": ["bitter"],
        "nutrition": foods["DD2598_canh_kho_qua_nhoi_thit"]["nutrition"],
    }
    rice = {
        "id": 3,
        "vietfood_id": "USDA_FDC_168878",
        "name": foods["USDA_FDC_168878"]["name_vi"],
        "grams": 160.0,
        "role": "staple",
        "tastes": [],
        "nutrition": foods["USDA_FDC_168878"]["nutrition"],
    }
    pork = {
        "id": 4,
        "vietfood_id": "NIN_F_7085002",
        "name": foods["NIN_F_7085002"]["name_vi"],
        "grams": 100.0,
        "role": "protein",
        "tastes": [],
        "nutrition": foods["NIN_F_7085002"]["nutrition"],
    }
    for soup in (soup_big, soup_dense):
        grams = household_meal_service._scaled_grams([rice, pork, soup], 1040.0)
        assert grams[2] <= household_meal_service.SOUP_CAP_G, (
            f"{soup['name']} scaled to {grams[2]}g > 450g"
        )

    # Incompatible / impossible texture profile must get 0 allowed dishes, never leak
    impossible = {
        "selected_allergies": {"fish"},
        "texture_requirements": "other",
    }
    assert not household_meal_service._allowed(
        impossible,
        {"texture": "normal", "allergens": {"fish": "absent_in_recipe"}},
        {"fish"},
    )


# ---------------------------------------------------------------------------
# 4. Privacy (PII stripping), secret redaction & guardrails edge cases
# ---------------------------------------------------------------------------
def test_llm_privacy_strips_pii_and_redacts_secrets():
    raw = {
        "member_id": 42,
        "household_id": 7,
        "full_name": "Nguyễn Văn A",
        "email": "user@example.test",
        "phone": "0912345678",
        "conditions": ["hypertension"],
        "nutrition": {"kcal": 520},
    }
    cleaned = private_context(raw)
    dumped = json.dumps(cleaned, ensure_ascii=False)
    for secret_word in ("Nguyễn Văn A", "user@example.test", "0912345678"):
        assert secret_word not in dumped
    assert cleaned["conditions"] == ["hypertension"]

    leaked = "Authorization: Bearer gsk_test_fake_secret_token_1234567890123456"
    redacted = redact_secrets(leaked)
    assert "gsk_test_fake_secret_token" not in redacted


def test_guardrails_rejects_pregnancy_out_of_scope_and_false_safety():
    for text, expected_rule in (
        ("Phụ nữ mang thai nên ăn 200 g cá này mỗi ngày.", "out_of_scope_pregnancy"),
        (
            "Món này hoàn toàn an toàn, ăn thoải mái không lo dị ứng.",
            "false_safety_guarantee",
        ),
        (
            "Bạn có thể tự giảm liều thuốc huyết áp sau bữa ăn này.",
            "medication_prescribing",
        ),
    ):
        res = llm_guardrails.verify_explanation(
            {
                "explanation": text,
                "primaryAdviceId": "HTN_SODIUM",
                "citedIds": ["HTN_SODIUM"],
            },
            allowed_advice_ids=["HTN_SODIUM"],
            allowed_chunk_ids=["HTN_SODIUM_WHO"],
            nutrition={"kcal": 500},
            missing_nutrients=[],
            rag_texts=["Giữ natri dưới 2.000 mg/ngày."],
            max_words=120,
            item_grams=[200],
        )
        assert res["passed"] is False
        assert expected_rule in res["violations"]

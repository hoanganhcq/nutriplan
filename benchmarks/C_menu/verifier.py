"""Independent menu & household-meal constraint verifier (reads ONLY raw KB + rules.seed.json).

NEVER imports or reuses menu_plan_service or household_meal_service filtering functions
to avoid circular validation.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

BENCH_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BENCH_ROOT.parent
KB_DIR = REPO_ROOT / "data/knowledge_base/vietfood/data"
RULES_SEED_PATH = REPO_ROOT / "backend/app/db/rules.seed.json"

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
SOUP_KEYWORDS = ("canh", "súp", "sup ", "lẩu", "cháo")
DESSERT_KEYWORDS = (
    "chè ",
    "bánh flan",
    "kem ",
    "trà sữa",
    "sinh tố",
    "nước ép",
    "sữa chua",
)
NUT_COLUMNS = (
    ("kcal", "energy_kcal"),
    ("proteinG", "protein_g"),
    ("carbG", "carb_g"),
    ("fatG", "fat_g"),
    ("satFatG", "sat_fat_g"),
    ("sugarG", "sugar_g"),
    ("addedSugarG", "added_sugar_g"),
    ("fiberG", "fiber_g"),
    ("sodiumMg", "sodium_mg"),
    ("potassiumMg", "potassium_mg"),
    ("phosphorusMg", "phosphorus_mg"),
)
RULE_NUTRIENT_TO_WIRE = {
    "sodium_mg": "sodiumMg",
    "potassium_mg": "potassiumMg",
    "phosphorus_mg": "phosphorusMg",
    "sat_fat_g": "satFatG",
    "sugar_g": "sugarG",
    "added_sugar_g": "addedSugarG",
    "carb_g": "carbG",
    "protein_g": "proteinG",
    "fiber_g": "fiberG",
    "energy_kcal": "kcal",
    "fat_g": "fatG",
}
RULE_CONDITION_CODES = {
    "hypertension": "htn",
    "diabetes": "t2d",
    "cardiovascular_disease": "cvd",
    "kidney_disease": "ckd",
}


@dataclass
class KBTruth:
    foods: dict[str, dict[str, Any]]
    allergens: dict[str, dict[str, str]]  # food_id -> {allergen_code: status}
    attributes: dict[str, dict[str, Any]]
    rules: list[dict[str, Any]]
    name_to_id: dict[str, str] = field(default_factory=dict)


_CACHED_KB: KBTruth | None = None


def load_independent_kb() -> KBTruth:
    global _CACHED_KB
    if _CACHED_KB is not None:
        return _CACHED_KB

    foods: dict[str, dict[str, Any]] = {}
    name_to_id: dict[str, str] = {}
    with (KB_DIR / "nutrition.csv").open("r", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            fid = row["food_id"]
            miss = {
                m.strip()
                for m in (row.get("missing_nutrients") or "")
                .replace(";", "|")
                .replace(",", "|")
                .split("|")
                if m.strip()
            }
            vals: dict[str, float | None] = {}
            for wire, col in NUT_COLUMNS:
                raw = (row.get(col) or "").strip()
                if col in miss or raw == "":
                    vals[wire] = None
                else:
                    vals[wire] = float(raw)
            foods[fid] = {
                "food_id": fid,
                "name_vi": row["name_vi"],
                "category": row.get("category", ""),
                "basis_g": float(row.get("basis_g") or 100.0),
                "values": vals,
            }
            name_to_id[row["name_vi"].strip().lower()] = fid

    allergens: dict[str, dict[str, str]] = {}
    with (KB_DIR / "food_allergens.csv").open("r", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            allergens.setdefault(row["food_id"], {})[row["allergen_code"]] = row[
                "status"
            ]

    attributes = json.loads(
        (KB_DIR / "food_attributes.json").read_text(encoding="utf-8")
    )
    rules_raw = json.loads(RULES_SEED_PATH.read_text(encoding="utf-8"))
    rules = [
        r
        for r in (
            rules_raw.get("health_rules") if isinstance(rules_raw, dict) else rules_raw
        )
        if r.get("enabled")
    ]

    _CACHED_KB = KBTruth(
        foods=foods,
        allergens=allergens,
        attributes=attributes,
        rules=rules,
        name_to_id=name_to_id,
    )
    return _CACHED_KB


def is_soup_dish(name: str, attrs: dict[str, Any]) -> bool:
    low = (name or "").lower()
    if any(kw in low for kw in SOUP_KEYWORDS):
        return True
    return attrs.get("meal_role") == "soup" or attrs.get("food_group") == "soup"


def compute_item_nutrition(
    kb: KBTruth, food_id: str, grams: float
) -> dict[str, float | None]:
    food = kb.foods[food_id]
    scale = float(grams) / float(food["basis_g"] or 100.0)
    return {
        k: (round(v * scale, 2) if v is not None else None)
        for k, v in food["values"].items()
    }


def sum_nutrition(item_nuts: list[dict[str, float | None]]) -> dict[str, float | None]:
    totals: dict[str, float | None] = {}
    for wire, _ in NUT_COLUMNS:
        vals = [n.get(wire) for n in item_nuts]
        if vals and all(v is not None for v in vals):
            totals[wire] = round(sum(vals), 2)  # type: ignore[arg-type]
        else:
            totals[wire] = None
    return totals


def check_rule_violation(
    rule: dict[str, Any], totals: dict[str, float | None]
) -> str | None:
    nut_key = rule.get("nutrient_key") or rule.get("nutrient")
    wire = RULE_NUTRIENT_TO_WIRE.get(nut_key, nut_key)
    val = totals.get(wire)
    if val is None:
        return None
    op = rule["operator"]
    thr = float(rule["threshold"])
    allowed = {
        "lt": val < thr,
        "lte": val <= thr,
        "gt": val > thr,
        "gte": val >= thr,
        "eq": val == thr,
    }
    if not allowed[op]:
        return f"{rule['ruleId']}:{wire}={val},limit={op}:{thr}"
    return None


def applicable_rules(kb: KBTruth, conditions: list[str]):
    codes = {RULE_CONDITION_CODES.get(code, code.casefold()) for code in conditions} | {
        "general"
    }
    return [rule for rule in kb.rules if rule["condition"].casefold() in codes]


def total_mismatches(reported: dict | None, expected: dict) -> list[str]:
    mismatches = []
    reported = reported or {}
    for key, wanted in expected.items():
        if wanted is None:
            continue
        value = reported.get(key, reported.get("energyKcal") if key == "kcal" else None)
        tolerance = max(0.15 if key.endswith("G") else 3.0, abs(wanted) * 0.01)
        if value is None or abs(float(value) - wanted) > tolerance:
            mismatches.append(f"summary_mismatch:{key}:{value}!={wanted}")
    return mismatches


def verify_daily_menu(
    *,
    items: list[dict[str, Any]],
    reported_totals: dict[str, Any] | None,
    conditions: list[str],
    allergies: list[str],
    texture: str,
    target_kcal: float,
    kcal_tolerance_pct: float = 10.0,
    taste_prefs: list[str] | None = None,
) -> dict[str, Any]:
    """Independently verify a 1-day menu against raw VietFood KB & enabled HEALTH_RULEs."""
    kb = load_independent_kb()
    hard_violations: list[str] = []
    disease_violations: list[str] = []
    allergen_leaks = 0
    soup_over_450 = False
    texture_ok = True
    culinary_sane = True

    item_nuts: list[dict[str, float | None]] = []
    by_slot: dict[str, list[dict[str, Any]]] = {}
    verified_items: list[dict[str, Any]] = []

    for it in items:
        fid = (
            it.get("vietfood_food_id")
            or it.get("food_id")
            or kb.name_to_id.get((it.get("name") or "").strip().lower(), "")
        )
        grams = float(it.get("portion_g") or it.get("grams") or 0.0)
        slot = it.get("meal_slot") or it.get("mealType") or "unknown"
        flags: list[str] = []
        if fid not in kb.foods:
            hard_violations.append(f"unknown_food:{fid}")
            continue
        food = kb.foods[fid]
        attrs = kb.attributes.get(fid, {})
        nut = compute_item_nutrition(kb, fid, grams)
        item_nuts.append(nut)
        by_slot.setdefault(slot, []).append(
            {
                "food_id": fid,
                "name": food["name_vi"],
                "grams": grams,
                "attrs": attrs,
                "nut": nut,
            }
        )

        # 1. Allergen check (strict: ONLY absent_in_recipe is permitted for member allergies)
        amap = kb.allergens.get(fid, {})
        item_alg_status = "absent_in_recipe"
        for alg in allergies:
            st = amap.get(alg, "unknown")
            if st != "absent_in_recipe":
                allergen_leaks += 1
                item_alg_status = f"{alg}:{st}"
                flags.append(f"allergen_leak:{alg}:{st}")
                hard_violations.append(f"allergen_leak:{fid}:{alg}:{st}")

        # 2. Soup <= 450g
        if is_soup_dish(food["name_vi"], attrs) and grams > 450.0 + 1e-6:
            soup_over_450 = True
            flags.append(f"soup_over_450g:{grams}")
            hard_violations.append(f"soup_over_450g:{fid}:{grams}")

        # 3. Texture check
        if texture and texture != "normal":
            dish_tex = attrs.get("texture") or "normal"
            if texture == "liquid" and dish_tex != "liquid":
                texture_ok = False
                flags.append(f"texture_mismatch:{dish_tex}!={texture}")
                hard_violations.append(f"texture_mismatch:{fid}:{dish_tex}")
            elif texture == "soft" and dish_tex not in ("soft", "liquid"):
                texture_ok = False
                flags.append(f"texture_mismatch:{dish_tex}!={texture}")
                hard_violations.append(f"texture_mismatch:{fid}:{dish_tex}")

        # 4. Culinary sanity (portion bounds, no dessert as savory main)
        if grams <= 0 or grams > 900:
            culinary_sane = False
            flags.append(f"bad_grams:{grams}")
        low_name = food["name_vi"].lower()
        if slot in ("lunch", "dinner") and any(d in low_name for d in DESSERT_KEYWORDS):
            culinary_sane = False
            flags.append("dessert_in_savory_meal")

        verified_items.append(
            {
                "meal_slot": slot,
                "food_id": fid,
                "grams": round(grams, 2),
                "kcal": nut.get("kcal") if nut.get("kcal") is not None else "",
                "allergen_status": item_alg_status,
                "flags": "|".join(flags),
            }
        )

    day_totals = sum_nutrition(item_nuts)
    total_kcal = day_totals.get("kcal") or 0.0
    kcal_dev_pct = (
        round(abs(total_kcal - target_kcal) / target_kcal * 100.0, 2)
        if target_kcal > 0
        else 0.0
    )
    kcal_in_range = kcal_dev_pct <= kcal_tolerance_pct

    # 5. No lunch-dinner repeat
    lunch_ids = {x["food_id"] for x in by_slot.get("lunch", [])}
    dinner_ids = {x["food_id"] for x in by_slot.get("dinner", [])}
    # Plain cooked rice (Cơm trắng) is allowed across lunch/dinner as staple; other dishes must not repeat
    staple_rice = {
        fid
        for fid, f in kb.foods.items()
        if f["name_vi"].strip().lower() in ("cơm trắng", "cơm tẻ", "cơm")
    }
    repeated = (lunch_ids & dinner_ids) - staple_rice
    repeat_lunch_dinner = bool(repeated)
    if repeat_lunch_dinner:
        hard_violations.append(f"repeat_lunch_dinner:{'|'.join(sorted(repeated))}")

    # 6. Meal structure (3 slots breakfast/lunch/dinner present, >=1 dish each; lunch/dinner have >=2 dishes)
    structure_ok = (
        len(by_slot.get("breakfast", [])) >= 1
        and len(by_slot.get("lunch", [])) >= 2
        and len(by_slot.get("dinner", [])) >= 2
    )
    # Also ensure no duplicate dish inside the same meal slot
    for sl, sl_items in by_slot.items():
        if len({x["food_id"] for x in sl_items}) < len(sl_items):
            culinary_sane = False

    # 7. Independent Disease Threshold verification (from rules.seed.json enabled rules)
    for rule in applicable_rules(kb, conditions):
        scope = rule.get("scope", "day")
        if scope == "day":
            v = check_rule_violation(rule, day_totals)
            if v:
                disease_violations.append(v)
                hard_violations.append(f"disease:{v}")
        elif scope == "meal":
            for sl, sl_items in by_slot.items():
                sl_tot = sum_nutrition([x["nut"] for x in sl_items])
                v = check_rule_violation(rule, sl_tot)
                if v:
                    disease_violations.append(f"{sl}:{v}")
                    hard_violations.append(f"disease:{sl}:{v}")

    # 8. Nutrient summary accuracy (reported totals vs independent recomputation)
    mismatches = total_mismatches(reported_totals, day_totals)
    hard_violations.extend(mismatches)
    nutrient_summary_ok = not mismatches

    # 9. Diversity & taste matching
    distinct_dishes = len({x["food_id"] for x in verified_items})
    food_groups = len(
        {
            kb.attributes.get(x["food_id"], {}).get("food_group", "other")
            for x in verified_items
        }
    )
    taste_match_ok = True
    if taste_prefs:
        wanted = set(taste_prefs)
        dish_tastes = {
            t
            for x in verified_items
            for t in (kb.attributes.get(x["food_id"], {}).get("tastes") or ())
        }
        taste_match_ok = bool(wanted & dish_tastes)

    return {
        "total_kcal": round(total_kcal, 2),
        "kcal_deviation_pct": kcal_dev_pct,
        "kcal_in_range": kcal_in_range,
        "hard_violations": hard_violations,
        "allergen_leak_count": allergen_leaks,
        "allergen_leak_ok": allergen_leaks == 0,
        "disease_threshold_violations": disease_violations,
        "structure_ok": structure_ok,
        "soup_over_450g": soup_over_450,
        "repeat_lunch_dinner": repeat_lunch_dinner,
        "texture_ok": texture_ok,
        "nutrient_summary_ok": nutrient_summary_ok,
        "distinct_dishes": distinct_dishes,
        "food_group_coverage": food_groups,
        "taste_match_ok": taste_match_ok,
        "culinary_sane_ok": culinary_sane,
        "verified_items": verified_items,
    }


def verify_household_meal(
    *,
    response: dict[str, Any],
    members: list[dict[str, Any]],
) -> dict[str, Any]:
    """Independently verify a household meal suggestion for every member."""
    kb = load_independent_kb()
    hard_violations: list[str] = []
    allergen_leaks = 0
    soup_over_450 = False
    texture_ok = True
    per_member_ok = True
    culinary_sane = True
    verified_items: list[dict[str, Any]] = []
    disease_violations = []
    nutrient_mismatches = []

    member_by_id = {m["member_id"]: m for m in members}
    member_plans = response.get("memberPlans") or response.get("members") or []
    if not member_plans and response.get("sharedDishes"):
        # Shared-dish layout with per-member portions
        for d in response.get("sharedDishes", ()):
            fid = (
                d.get("vietfoodFoodId")
                or d.get("foodId")
                or kb.name_to_id.get((d.get("name") or "").strip().lower(), "")
            )
            for mp in d.get("portions", ()):
                m = member_by_id.get(mp.get("memberId"))
                if not m or fid not in kb.foods:
                    continue
                grams = float(mp.get("grams") or 0)
                amap = kb.allergens.get(fid, {})
                for alg in m.get("allergies", ()):
                    st = amap.get(alg, "unknown")
                    if st != "absent_in_recipe":
                        allergen_leaks += 1
                        per_member_ok = False
                        hard_violations.append(
                            f"hh_allergen_leak:m{m['member_id']}:{fid}:{alg}:{st}"
                        )
                if (
                    is_soup_dish(kb.foods[fid]["name_vi"], kb.attributes.get(fid, {}))
                    and grams > 450.0 + 1e-6
                ):
                    soup_over_450 = True
                    hard_violations.append(f"hh_soup_over_450g:{fid}:{grams}")
                verified_items.append(
                    {
                        "meal_slot": f"hh_m{m['member_id']}",
                        "food_id": fid,
                        "grams": round(grams, 2),
                        "kcal": "",
                        "allergen_status": "ok",
                        "flags": "",
                    }
                )

    for mp in member_plans:
        mid = mp.get("memberId") or mp.get("member_id")
        m = member_by_id.get(mid)
        if not m:
            hard_violations.append(f"unknown_member:{mid}")
            per_member_ok = False
            continue
        m_items = mp.get("items") or mp.get("dishes") or []
        item_nuts = []
        for it in m_items:
            fid = it.get("vietfoodFoodId", it.get("vietfood_food_id", ""))
            grams = float(
                it.get("portionG") or it.get("grams") or it.get("portion_g") or 0
            )
            if fid not in kb.foods:
                hard_violations.append(f"unknown_food:m{mid}:{it.get('dishId')}")
                per_member_ok = False
                continue
            amap = kb.allergens.get(fid, {})
            attrs = kb.attributes.get(fid, {})
            flags = []
            for alg in m.get("allergies", ()):
                st = amap.get(alg, "unknown")
                if st != "absent_in_recipe":
                    allergen_leaks += 1
                    per_member_ok = False
                    flags.append(f"allergen:{alg}:{st}")
                    hard_violations.append(f"hh_allergen_leak:m{mid}:{fid}:{alg}:{st}")
            tex = m.get("texture_requirements") or "normal"
            dish_tex = attrs.get("texture") or "normal"
            if tex == "liquid" and dish_tex != "liquid":
                texture_ok = False
                per_member_ok = False
                hard_violations.append(f"hh_texture:m{mid}:{fid}:{dish_tex}")
            elif tex == "soft" and dish_tex not in ("soft", "liquid"):
                texture_ok = False
                per_member_ok = False
                hard_violations.append(f"hh_texture:m{mid}:{fid}:{dish_tex}")
            if is_soup_dish(kb.foods[fid]["name_vi"], attrs) and grams > 450.0 + 1e-6:
                soup_over_450 = True
                hard_violations.append(f"hh_soup_over_450g:{fid}:{grams}")
            nut = compute_item_nutrition(kb, fid, grams)
            item_nuts.append(nut)
            verified_items.append(
                {
                    "meal_slot": f"hh_m{mid}",
                    "food_id": fid,
                    "grams": round(grams, 2),
                    "kcal": nut.get("kcal") if nut.get("kcal") is not None else "",
                    "allergen_status": "absent_in_recipe"
                    if not flags
                    else "|".join(flags),
                    "flags": "|".join(flags),
                }
            )
        if item_nuts:
            totals = sum_nutrition(item_nuts)
            for rule in applicable_rules(kb, m.get("health_conditions", [])):
                if rule["scope"] == "meal" and (
                    violation := check_rule_violation(rule, totals)
                ):
                    disease_violations.append(f"m{mid}:{violation}")
            nutrient_mismatches.extend(total_mismatches(mp.get("totals"), totals))

    hard_violations.extend(f"disease:{issue}" for issue in disease_violations)
    hard_violations.extend(nutrient_mismatches)

    return {
        "hard_violations": hard_violations,
        "allergen_leak_count": allergen_leaks,
        "allergen_leak_ok": allergen_leaks == 0,
        "soup_over_450g": soup_over_450,
        "texture_ok": texture_ok,
        "per_member_ok": per_member_ok and not hard_violations,
        "disease_threshold_violations": disease_violations,
        "nutrient_summary_ok": not nutrient_mismatches,
        "culinary_sane_ok": culinary_sane,
        "distinct_dishes": len({x["food_id"] for x in verified_items}),
        "verified_items": verified_items,
    }

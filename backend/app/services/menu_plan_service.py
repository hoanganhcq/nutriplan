import html
import json
import math
import random
import time
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from itertools import product
from pathlib import Path

from app.core.exceptions import AppException
from app.repositories import dish_repository, menu_plan_repository, rule_repository
from app.schemas.e2e import MenuGenerateInput
from app.services import consent_service, menu_fallback_optimizer, vietfood
from app.services.ownership import member

ALLERGEN_CAUTION_MESSAGE = menu_fallback_optimizer.ALLERGEN_CAUTION_MESSAGE

MEAL_TYPES = ("breakfast", "lunch", "dinner", "snack", "snack2", "snack3")
MEAL_LABELS = {
    "breakfast": "Bữa sáng",
    "lunch": "Bữa trưa",
    "dinner": "Bữa tối",
    "snack": "Bữa phụ",
    "snack2": "Bữa phụ 2",
    "snack3": "Bữa phụ 3",
}
MEAL_SHARES = {"breakfast": 35, "lunch": 40, "dinner": 25}
MAIN_MEAL_COUNTS = {"breakfast": (1, 2), "lunch": (3, 4, 5), "dinner": (3, 4, 5)}
MEDICAL_KB_PATH = (
    Path(__file__).resolve().parents[3]
    / "data/knowledge_base/vietfood/data/medical_alert_kb.json"
)
EFFORT = {"easy": 1.0, "medium": 0.7, "hard": 0.4}
NUTRIENTS = {
    "energyKcal": "kcal_per_100g",
    "proteinG": "protein_per_100g",
    "carbG": "carb_per_100g",
    "fatG": "fat_per_100g",
    "sugarG": "sugar_per_100g",
    "fiberG": "fiber_per_100g",
    "sodiumMg": "sodium_mg_per_100g",
    "potassiumMg": "potassium_mg_per_100g",
    "phosphorusMg": "phosphorus_mg_per_100g",
}
RULE_NUTRIENTS = {
    "kcal": "energyKcal",
    "energyKcal": "energyKcal",
    "sodium_mg": "sodiumMg",
    "sodiumMg": "sodiumMg",
    "potassium_mg": "potassiumMg",
    "potassiumMg": "potassiumMg",
    "phosphorus_mg": "phosphorusMg",
    "phosphorusMg": "phosphorusMg",
    "protein_g": "proteinG",
    "proteinG": "proteinG",
    "carb_g": "carbG",
    "carbG": "carbG",
    "fat_g": "fatG",
    "fatG": "fatG",
    "sugar_g": "sugarG",
    "sugarG": "sugarG",
    "fiber_g": "fiberG",
    "fiberG": "fiberG",
}
CONDITION_CODES = {
    "diabetes": {"diabetes", "t2d"},
    "kidney_disease": {"kidney_disease", "ckd"},
    "cardiovascular_disease": {"cardiovascular_disease", "cvd"},
    # Historical profiles retain their original condition and rule coverage.
    "hypertension": {"hypertension", "htn"},
}
MAX_SEARCH_NODES = 8000
EVIDENCE_GAPS = {
    "rule_coverage",
    "rule_source",
    "nutrition_data",
    "ruleset",
    "medical_kb",
}
UNVERIFIED_ALLERGENS = "Chưa có dữ liệu dị ứng đã xác minh cho món ăn."


@lru_cache(maxsize=1)
def _medical_kb():
    try:
        return json.loads(MEDICAL_KB_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _medical_kb_issues(conditions):
    conditions = {
        condition.casefold() for condition in conditions if condition != "none"
    }
    if not conditions:
        return []
    knowledge = _medical_kb()
    if not knowledge:
        return ["Chưa tải được kho cảnh báo bệnh lý VietFood."]
    groups = [
        group
        for group in knowledge["condition_codes"]
        if conditions.intersection(code.casefold() for code in group["profile_codes"])
    ]
    messages = []
    if groups:
        labels = ", ".join(group["label_vi"] for group in groups)
        version = knowledge["version"]
        if not knowledge["production_enabled"]:
            messages.append(
                f"Kho bệnh lý VietFood ({version}) có dữ liệu tham chiếu cho {labels}, "
                "nhưng là bản nháp chưa được duyệt để đánh giá thực đơn."
            )
        else:
            messages.append(
                f"Kho bệnh lý VietFood ({version}) nhận diện nhóm {labels}. "
                "Các cảnh báo trong kho cần dữ liệu lâm sàng "
                "và khẩu phần thực tế đã xác nhận."
            )
    mapped = {code.casefold() for group in groups for code in group["profile_codes"]}
    if conditions - mapped:
        messages.append("Kho bệnh lý VietFood chưa bao phủ tất cả bệnh lý trong hồ sơ.")
    return messages


def _can_use_validation(validation, mode="draft"):
    if mode == "verified":
        return validation["hardConstraintsPassed"]
    return not any(
        issue["type"] not in EVIDENCE_GAPS for issue in validation["violations"]
    )


def _plan_goal(plan, profile):
    options = json.loads(plan.get("generation_json") or "{}")
    return options.get("energyGoalKcal") or profile.get("energy_target_kcal")


def _food_issues(profile, food):
    issues = []
    if not food.get("source_name") or not food.get("source_url"):
        issues.append("Thiếu nguồn dữ liệu dinh dưỡng.")
    for column in (
        "kcal_per_100g",
        "protein_per_100g",
        "carb_per_100g",
        "fat_per_100g",
    ):
        value = food.get(column)
        if value is None or not math.isfinite(float(value)) or float(value) < 0:
            issues.append("Dữ liệu năng lượng hoặc chất dinh dưỡng chưa đầy đủ.")
            break
    allergies = _json_list(profile.get("allergies"))
    if allergies is None:
        issues.append("Thông tin dị ứng của thành viên chưa hợp lệ.")
    elif allergy_codes := set(allergies) - {"none"}:
        allergens = _json_list(food.get("allergen_codes"))
        mapped = vietfood.allergen_statuses(food.get("vietfood_food_id"))
        if any(mapped.get(code) == "contains" for code in allergy_codes):
            issues.append("Món tham chiếu có chứa chất gây dị ứng của thành viên.")
        elif food.get("allergen_verified") and allergy_codes.intersection(
            allergens or []
        ):
            issues.append("Món ăn chứa chất gây dị ứng của thành viên.")
        elif any(mapped.get(code) == "possible" for code in allergy_codes):
            issues.append(
                "Món tham chiếu có thể chứa dị nguyên trong hồ sơ thành viên."
            )
        elif mapped and any(
            mapped.get(code) != "absent_in_recipe" for code in allergy_codes
        ):
            issues.append(UNVERIFIED_ALLERGENS)
        elif not mapped and (
            food.get("vietfood_food_id")
            or not food.get("allergen_verified")
            or allergens is None
        ):
            issues.append(UNVERIFIED_ALLERGENS)
    texture = profile.get("texture_requirements")
    if texture and texture != "normal" and food.get("texture") != texture:
        issues.append("Kết cấu món ăn không đáp ứng hồ sơ thành viên.")
    return issues


def _json_list(value):
    if isinstance(value, str):
        try:
            value = json.loads(value or "[]")
        except ValueError:
            return None
    return value if isinstance(value, list) else None


def _as_float(value):
    return float(value) if value is not None else None


def _iso(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


def _item_nutrition(item):
    grams = _as_float(item.get("portion_g"))
    result = {}
    for output, column in NUTRIENTS.items():
        amount = item.get(column)
        result[output] = (
            round(float(amount) * grams / 100, 2)
            if amount is not None and grams is not None
            else None
        )
    return result


def _nutrition_totals(items):
    if not items:
        return {key: None for key in NUTRIENTS}
    nutrients = [_item_nutrition(item) for item in items]
    return {
        key: (
            round(sum(row[key] for row in nutrients), 2)
            if all(row[key] is not None for row in nutrients)
            else None
        )
        for key in NUTRIENTS
    }


def _violated(operator, value, threshold):
    checks = {
        "lt": value >= threshold,
        "lte": value > threshold,
        "gt": value <= threshold,
        "gte": value < threshold,
        "eq": value != threshold,
    }
    if operator not in checks:
        raise ValueError(f"Unsupported menu rule operator: {operator}")
    return checks[operator]


def _condition_codes(profile):
    conditions = _json_list(profile.get("health_conditions"))
    if conditions is None:
        return None, set()
    codes = set()
    for condition in conditions:
        if condition == "none":
            continue
        codes.update(CONDITION_CODES.get(condition, {condition.casefold()}))
    return conditions, codes


def _rule_contexts(rule, items):
    scope = rule["scope"]
    if scope == "dish":
        return [[item] for item in items]
    if scope == "day":
        return [items]
    if scope == "meal":
        groups = defaultdict(list)
        for item in items:
            groups[item["meal_type"]].append(item)
        return [groups[key] for key in sorted(groups)]
    raise ValueError(f"Unsupported menu rule scope: {scope}")


def _menu_layout_issue(items, goal):
    meals = defaultdict(list)
    for item in items:
        meals[item["meal_type"]].append(item)
    for meal, rows in meals.items():
        counts = MAIN_MEAL_COUNTS.get(meal, (1,))
        if len(rows) not in counts or len({row["food_id"] for row in rows}) != len(
            rows
        ):
            return (
                "Số món trong bữa chưa đúng yêu cầu hoặc có món trùng trong cùng bữa."
            )
    totals = {
        meal: _nutrition_totals(rows)["energyKcal"] for meal, rows in meals.items()
    }
    if any(total is None for total in totals.values()):
        return "Thiếu dữ liệu năng lượng để kiểm tra thực đơn."
    dinner = totals.get("dinner")
    if dinner is not None and any(
        totals[meal] <= dinner for meal in ("breakfast", "lunch") if meal in totals
    ):
        return "Calo bữa sáng và bữa trưa phải cao hơn bữa tối."
    if abs(sum(totals.values()) - goal) > max(2, goal * 0.05):
        return "Tổng calo lệch quá xa mức đã nhập."
    return None


def _validate_day(db, profile, items, day_date, enabled_rules=None, energy_goal=None):
    violations = []
    if not items:
        return [
            {
                "date": day_date.isoformat(),
                "type": "coverage",
                "ruleId": None,
                "message": "The day has no meals to validate.",
            }
        ], None

    for item in items:
        issues = _food_issues(profile, item)
        grams = _as_float(item.get("portion_g"))
        if grams is None or not math.isfinite(grams) or not 0 < grams <= 10000:
            issues.append("Khối lượng món ăn chưa hợp lệ.")
        violations.extend(
            {
                "date": day_date.isoformat(),
                "mealType": item.get("meal_type"),
                "itemId": item.get("menu_item_id"),
                "type": "food_data",
                "ruleId": None,
                "message": reason,
            }
            for reason in issues
        )

    conditions, codes = _condition_codes(profile)
    if conditions is None:
        violations.append(
            {
                "date": day_date.isoformat(),
                "type": "profile",
                "ruleId": None,
                "message": "The member condition profile is invalid.",
            }
        )
        return violations, None

    if energy_goal is not None:
        issue = _menu_layout_issue(items, energy_goal)
        if issue:
            violations.append(
                {
                    "date": day_date.isoformat(),
                    "type": "meal_layout",
                    "ruleId": None,
                    "message": issue,
                }
            )
        violations.extend(
            {
                "date": day_date.isoformat(),
                "type": "medical_kb",
                "ruleId": None,
                "message": message,
            }
            for message in _medical_kb_issues(conditions)
        )

    rules = (
        enabled_rules
        if enabled_rules is not None
        else rule_repository.enabled_rules(db)
    )
    applicable = [
        rule
        for rule in rules
        if rule["condition_name"].casefold() == "general"
        or rule["condition_name"].casefold() in codes
    ]
    if not applicable:
        violations.append(
            {
                "date": day_date.isoformat(),
                "type": "rule_coverage",
                "ruleId": None,
                "message": "Chưa có bộ quy tắc sức khỏe phù hợp đã được bật.",
            }
        )
    for condition in conditions:
        if condition != "none" and not any(
            rule["condition_name"].casefold()
            in CONDITION_CODES.get(condition, {condition.casefold()})
            for rule in rules
        ):
            violations.append(
                {
                    "date": day_date.isoformat(),
                    "type": "rule_coverage",
                    "ruleId": None,
                    "message": f"No enabled health rule covers condition {condition}.",
                }
            )

    versions = set()
    for rule in applicable:
        versions.add(rule["version"])
        if not all(
            rule.get(key)
            for key in (
                "source_org",
                "source_title",
                "source_year",
                "source_applicability",
                "source_updated_at",
                "source_url",
            )
        ):
            violations.append(
                {
                    "date": day_date.isoformat(),
                    "type": "rule_source",
                    "ruleId": rule["rule_id"],
                    "message": "An enabled health rule has incomplete source details.",
                }
            )
            continue
        nutrient = RULE_NUTRIENTS.get(rule["nutrient"], rule["nutrient"])
        for context in _rule_contexts(rule, items):
            totals = _nutrition_totals(context)
            value = totals.get(nutrient)
            if value is None:
                violations.append(
                    {
                        "date": day_date.isoformat(),
                        "mealType": context[0].get("meal_type"),
                        "itemId": context[0].get("menu_item_id"),
                        "type": "nutrition_data",
                        "ruleId": rule["rule_id"],
                        "message": f"Nutrition data for {rule['nutrient']} is missing.",
                    }
                )
                continue
            threshold = float(rule["threshold"])
            if _violated(rule["operator"], value, threshold):
                violations.append(
                    {
                        "date": day_date.isoformat(),
                        "mealType": context[0].get("meal_type"),
                        "itemId": context[0].get("menu_item_id"),
                        "type": "health_rule",
                        "ruleId": rule["rule_id"],
                        "message": (
                            f"{rule['nutrient']} violates the {rule['operator']} "
                            f"limit {threshold:g} {rule['unit']}."
                        ),
                    }
                )
    if len(versions) > 1:
        violations.append(
            {
                "date": day_date.isoformat(),
                "type": "ruleset",
                "ruleId": None,
                "message": "Enabled health rules have different versions.",
            }
        )
    return violations, next(iter(versions), None)


def _validate_plan(
    db, profile, items, start_date, days, enabled_rules=None, energy_goal=None
):
    violations = []
    versions = set()
    for day_index in range(1, days + 1):
        day_date = start_date + timedelta(days=day_index - 1)
        day_items = [item for item in items if item["day_index"] == day_index]
        day_violations, version = _validate_day(
            db, profile, day_items, day_date, enabled_rules, energy_goal
        )
        violations.extend(day_violations)
        if version:
            versions.add(version)
    if len(versions) > 1:
        violations.append(
            {
                "date": start_date.isoformat(),
                "type": "ruleset",
                "ruleId": None,
                "message": "Enabled health rules have different versions.",
            }
        )
    return {
        "hardConstraintsPassed": not violations,
        "assessmentStatus": "INSUFFICIENT_DATA"
        if any(issue["type"] in EVIDENCE_GAPS for issue in violations)
        else "ASSESSED",
        "warnings": [issue for issue in violations if issue["type"] in EVIDENCE_GAPS],
        "violations": violations,
        "rulesetVersion": next(iter(versions), None),
        "profileVersion": profile.get("profile_version", 1),
        "allergenCaution": ALLERGEN_CAUTION_MESSAGE,
    }


def _item_output(item):
    return {
        "itemId": item["menu_item_id"],
        "dishId": item["food_id"],
        "name": item["name"],
        "grams": _as_float(item["portion_g"]),
        "locked": bool(item.get("locked")),
        "reason": "Khẩu phần tính từ năng lượng và dữ liệu dinh dưỡng có nguồn.",
        "source": {"name": item.get("source_name"), "url": item.get("source_url")},
        "nutrition": _item_nutrition(item),
    }


def _soft_score(items, goal, preferred_ids, max_effort):
    count = len(items)
    if not count:
        return {
            "total": 0.0,
            "calorieFit": 0.0,
            "variety": 0.0,
            "foodGroupBalance": 0.0,
            "preference": 0.0,
            "ease": 0.0,
        }
    totals = _nutrition_totals(items)
    energy = totals["energyKcal"]
    calorie_fit = (
        max(0.0, 1 - abs(energy - goal) / goal) if energy is not None and goal else 0.0
    )
    variety = len({item["food_id"] for item in items}) / count
    categories = [item.get("category") for item in items if item.get("category")]
    balance = min(1.0, len(set(categories)) / min(count, 4)) if categories else 0.0
    preference = (
        sum(item["food_id"] in preferred_ids for item in items) / count
        if preferred_ids
        else 1.0
    )
    effort_scores = [EFFORT.get(item.get("cooking_effort"), 0.0) for item in items]
    ease = sum(effort_scores) / count
    if max_effort:
        ease = min(ease, EFFORT[max_effort])
    total = (
        0.4 * calorie_fit
        + 0.2 * variety
        + 0.15 * balance
        + 0.15 * preference
        + 0.1 * ease
    )
    return {
        "total": round(total, 2),
        "calorieFit": round(calorie_fit, 2),
        "variety": round(variety, 2),
        "foodGroupBalance": round(balance, 2),
        "preference": round(preference, 2),
        "ease": round(ease, 2),
    }


def _day_response(plan, day_index, items, goal):
    day_date = plan["start_date"] + timedelta(days=day_index - 1)
    groups = defaultdict(list)
    for item in items:
        if item["day_index"] == day_index:
            groups[item["meal_type"]].append(_item_output(item))
    meals = [
        {
            "mealType": meal_type,
            "items": groups[meal_type],
            "totals": _nutrition_totals(
                [
                    item
                    for item in items
                    if item["day_index"] == day_index and item["meal_type"] == meal_type
                ]
            ),
        }
        for meal_type in MEAL_TYPES
        if groups[meal_type]
    ]
    totals = _nutrition_totals(
        [item for item in items if item["day_index"] == day_index]
    )
    return {
        "date": day_date.isoformat(),
        "meals": meals,
        "dayTotals": totals,
        "goalDiff": {
            "energyKcal": (
                round(totals["energyKcal"] - goal, 2)
                if totals["energyKcal"] is not None and goal
                else None
            )
        },
    }


def _can_undo(db, plan_id, revision):
    return revision > 1 and bool(
        menu_plan_repository.get_revision(db, plan_id, revision - 1)
    )


def detail(db, session_id, plan_id):
    plan = menu_plan_repository.find_owned(db, plan_id, session_id)
    if not plan:
        raise AppException("NOT_FOUND", "Menu plan not found", 404)
    items = menu_plan_repository.items(db, plan_id)
    profile = member(db, session_id, plan["member_id"])
    goal = _plan_goal(plan, profile)
    generation = json.loads(plan.get("generation_json") or "{}")
    validation = json.loads(plan.get("validation_json") or "{}")
    score = (
        json.loads(plan["soft_score_json"])
        if plan.get("soft_score_json")
        else {"total": _as_float(plan.get("soft_score"))}
    )
    start_date = plan["start_date"]
    if isinstance(start_date, str):
        start_date = date.fromisoformat(start_date)
    days = plan["duration_days"]
    return {
        "planId": plan_id,
        "memberId": plan["member_id"],
        "memberName": profile.get("name"),
        "startDate": start_date.isoformat(),
        "energyGoalKcal": _as_float(goal),
        "planningMode": generation.get("planningMode", "verified"),
        "revision": plan["revision"],
        "canUndo": _can_undo(db, plan_id, plan["revision"]),
        "days": [
            _day_response(plan | {"start_date": start_date}, day, items, goal)
            for day in range(1, days + 1)
        ],
        "validation": validation,
        "softScore": score,
    }


def _candidate_pool(db, profile, excluded, max_effort):
    candidates = []
    rejected = []
    for raw_row in dish_repository.list_candidates(db):
        row = (
            menu_fallback_optimizer.enrich_dish_nutrition(raw_row)
            if raw_row.get("vietfood_food_id")
            else raw_row
        )
        if row["food_id"] in excluded:
            continue
        if row.get("entity_type", "DISH") != "DISH":
            continue
        portion = row.get("default_portion_g")
        if portion is None or not math.isfinite(float(portion)) or float(portion) <= 0:
            rejected.append(f"{row['name']}: incomplete nutrition or portion data")
            continue
        issues = _food_issues(profile, row)
        if issues:
            rejected.extend(f"{row['name']}: {issue}" for issue in issues)
            continue
        if float(row["kcal_per_100g"]) <= 0:
            continue
        if max_effort and (
            row.get("cooking_effort") not in EFFORT
            or EFFORT[row["cooking_effort"]] < EFFORT[max_effort]
        ):
            rejected.append(f"{row['name']}: cooking effort is not verified")
            continue
        candidates.append(row)
    reasons = sorted(set(rejected))
    if not candidates and any(
        reason.endswith(UNVERIFIED_ALLERGENS) for reason in reasons
    ):
        reasons.insert(
            0,
            "Hồ sơ có khai báo dị ứng nhưng chưa tìm được món phù hợp. "
            "Cần bổ sung dữ liệu dị ứng đã xác minh cho danh mục món ăn.",
        )
    return candidates, reasons


def _fallback_catalog_pool(db, excluded, max_effort):
    """All valid dishes eligible for global-minimum-error fallback optimization."""
    eligible = []
    for raw_row in dish_repository.list_candidates(db):
        row = (
            menu_fallback_optimizer.enrich_dish_nutrition(raw_row)
            if raw_row.get("vietfood_food_id")
            else dict(raw_row)
        )
        if row["food_id"] in excluded:
            continue
        if row.get("entity_type", "DISH") != "DISH":
            continue
        portion = row.get("default_portion_g")
        if portion is None or not math.isfinite(float(portion)) or float(portion) <= 0:
            continue
        kcal = _as_float(row.get("kcal_per_100g"))
        if kcal is None or not math.isfinite(kcal) or kcal <= 0:
            continue
        if max_effort and (
            row.get("cooking_effort") not in EFFORT
            or EFFORT[row["cooking_effort"]] < EFFORT[max_effort]
        ):
            continue
        eligible.append(row)
    return eligible


SOUP_WORDS = ("canh", "súp", "sup ", "lẩu", "cháo")
SOUP_CAP_G = 450.0


def _is_soupy_dish(dish):
    name = (dish.get("name") or "").lower()
    return any(word in name for word in SOUP_WORDS)


def _portion_for_energy(dish, target):
    default = float(dish["default_portion_g"])
    kcal_100 = float(dish["kcal_per_100g"])
    requested = target * 100 / kcal_100
    is_soup = _is_soupy_dish(dish)
    if is_soup or kcal_100 < 60:
        upper = min(default * 1.5, SOUP_CAP_G)
        lower = min(default * 0.5, upper)
    else:
        upper = default * 2
        lower = default * 0.5
    return round(max(0.1, min(10000, upper, max(lower, requested))), 1)


def _meal_targets(meal_types, goal):
    weights = {meal: MEAL_SHARES.get(meal, 10) for meal in meal_types}
    total_weight = sum(weights.values())
    return {meal: goal * weight / total_weight for meal, weight in weights.items()}


def _required_rule_columns(profile, enabled_rules):
    if not enabled_rules:
        return set()
    conditions, codes = _condition_codes(profile)
    if conditions is None:
        return set()
    columns = set()
    for rule in enabled_rules:
        cond = rule["condition_name"].casefold()
        if cond == "general" or cond in codes:
            nutrient = RULE_NUTRIENTS.get(rule["nutrient"], rule["nutrient"])
            if column := NUTRIENTS.get(nutrient):
                columns.add(column)
    return columns


def _slot_penalties(
    row, meal, meal_items, total_meal_slots, profile_conditions, attrs_map=None
):
    fid = row.get("vietfood_food_id")
    if not fid:
        return 0, 0
    attrs = (
        attrs_map.get(fid) if attrs_map is not None else vietfood.food_attributes(fid)
    )
    if not attrs:
        return 0, 0
    allowed_meals = attrs.get("meal_types", [])
    role = attrs.get("role", "")
    name_l = (row.get("name") or "").lower()

    culinary = 0
    if allowed_meals and meal not in allowed_meals:
        culinary += 12
    if meal in {"breakfast", "lunch", "dinner"} and role == "snack":
        culinary += 10

    used_roles = [
        (
            attrs_map.get(m.get("vietfood_food_id"), {})
            if attrs_map is not None
            else vietfood.food_attributes(m.get("vietfood_food_id"))
        ).get("role")
        for m in meal_items
    ]
    if total_meal_slots == 1:
        if role != "whole":
            culinary += 4
    elif total_meal_slots == 2:
        if "whole" in used_roles or role == "whole":
            culinary += 4
        if role in used_roles:
            culinary += 4
        if role not in {"staple", "protein"}:
            culinary += 2
    else:
        if "whole" in used_roles or role == "whole":
            culinary += 6
        if role in used_roles:
            culinary += 4
        if role not in {"staple", "protein", "vegetable"}:
            culinary += 3

    offal_or_shell = (
        "óc ",
        "bầu dục",
        "lòng ",
        "dạ dày",
        "tai lợn",
        "gan ",
        "mề ",
        "tim ",
        "ốc ",
        "sò ",
    )
    if any(k in name_l for k in offal_or_shell):
        culinary += 6 if meal == "breakfast" else 2

    clinical = 0
    if profile_conditions:
        if any(k in name_l for k in offal_or_shell[:8]) and (
            profile_conditions
            & {
                "cardiovascular_disease",
                "kidney_disease",
                "hypertension",
                "cvd",
                "ckd",
                "htn",
            }
        ):
            clinical += 8
        if any(
            k in name_l for k in ("chiên", "rán", "lạp xường", "patê", "quay", "nửa mỡ")
        ) and (
            profile_conditions
            & {
                "cardiovascular_disease",
                "hypertension",
                "diabetes",
                "cvd",
                "htn",
                "t2d",
            }
        ):
            clinical += 4
        sodium = _as_float(row.get("sodium_mg_per_100g"))
        if (
            any(
                k in name_l
                for k in (
                    "muối",
                    "mắm",
                    "dưa cải",
                    "cà pháo",
                    "kiệu",
                    "nhút",
                    "nem chua",
                    "chả quế",
                    "giò lụa",
                    "giò bò",
                    "giò thủ",
                    "chả lợn",
                    "xúc xích",
                )
            )
            or (sodium is not None and sodium > 500)
        ) and (
            profile_conditions
            & {
                "hypertension",
                "cardiovascular_disease",
                "kidney_disease",
                "htn",
                "cvd",
                "ckd",
            }
        ):
            clinical += 6
        sugar = _as_float(row.get("sugar_per_100g"))
        if (
            any(
                k in name_l
                for k in (
                    "chè ",
                    "bọc đường",
                    "coca",
                    "nước mía",
                    "bánh nướng",
                    "bánh dẻo",
                    "bánh ngọt",
                )
            )
            or (sugar is not None and sugar > 12)
        ) and (profile_conditions & {"diabetes", "t2d"}):
            clinical += 8
    return culinary, clinical


_TASTE_ALIASES = {
    "sour": "sour",
    "chua": "sour",
    "spicy": "spicy",
    "cay": "spicy",
    "sweet": "sweet",
    "ngọt": "sweet",
    "salty": "salty",
    "mặn": "salty",
    "bitter": "bitter",
    "đắng": "bitter",
}


def _active_profile_tastes(profile, profile_conditions):
    raw = (
        _json_list(profile.get("preferences"))
        or _json_list(profile.get("food_preferences"))
        or []
    )
    tastes = {
        _TASTE_ALIASES[key]
        for item in raw
        if isinstance(item, str) and (key := item.strip().casefold()) in _TASTE_ALIASES
    }
    if not tastes:
        return set()
    if (profile.get("age") or 0) >= 18:
        if profile_conditions & {"diabetes", "t2d", "t2dm"}:
            tastes.discard("sweet")
        if profile_conditions & {
            "hypertension",
            "htn",
            "cardiovascular_disease",
            "cvd",
            "kidney_disease",
            "ckd",
        }:
            tastes.discard("salty")
    return tastes


def _search_day(
    db,
    profile,
    day_date,
    day_index,
    meal_types,
    candidates,
    fixed_items,
    used_dishes,
    preferred_ids,
    goal,
    enabled_rules,
    rng,
    mode="draft",
    meal_targets=None,
    max_nodes=MAX_SEARCH_NODES,
):
    shuffled_candidates = rng.sample(candidates, len(candidates))
    rank = {row["food_id"]: index for index, row in enumerate(shuffled_candidates)}
    profile_conditions = {
        c.casefold()
        for c in (_json_list(profile.get("health_conditions")) or [])
        if c != "none"
    }
    profile_tastes = _active_profile_tastes(profile, profile_conditions)
    required_columns = _required_rule_columns(profile, enabled_rules)
    _, profile_codes = _condition_codes(profile)
    upper_day_limits = []
    upper_meal_limits = []
    for rule in enabled_rules:
        cond = rule["condition_name"].casefold()
        if cond != "general" and cond not in profile_codes:
            continue
        if rule["operator"] not in {"lt", "lte"}:
            continue
        nutrient = RULE_NUTRIENTS.get(rule["nutrient"], rule["nutrient"])
        column = NUTRIENTS.get(nutrient)
        if not column:
            continue
        limit_spec = (column, rule["operator"], float(rule["threshold"]))
        if rule["scope"] == "day":
            upper_day_limits.append(limit_spec)
        elif rule["scope"] == "meal":
            upper_meal_limits.append(limit_spec)
    attrs_map = {
        fid: vietfood.food_attributes(fid)
        for row in (*candidates, *fixed_items)
        if (fid := row.get("vietfood_food_id"))
    }
    meal_slot_counts = {m: meal_types.count(m) for m in set(meal_types)}
    chosen = []
    last_violations = []
    nodes = [0]

    def search(slot):
        nodes[0] += 1
        if nodes[0] > max_nodes:
            return None
        if slot == len(meal_types):
            trial = fixed_items + chosen
            energy = _nutrition_totals(trial)["energyKcal"]
            if energy is None or abs(energy - goal) > max(2, goal * 0.05):
                return None
            violations, _ = _validate_day(
                db,
                profile,
                trial,
                day_date,
                enabled_rules,
                goal if meal_targets is not None else None,
            )
            if _can_use_validation(
                {"hardConstraintsPassed": not violations, "violations": violations},
                mode,
            ):
                return list(chosen)
            if not last_violations:
                last_violations.extend(violations)
            return None

        meal = meal_types[slot]
        trial = fixed_items + chosen
        meal_items = [row for row in trial if row["meal_type"] == meal]
        target_items = meal_items if meal_targets is not None else trial
        current_energy = sum(
            _as_float(row.get("kcal_per_100g")) * float(row["portion_g"]) / 100
            for row in target_items
        )
        remaining = meal_types[slot:]
        if meal_targets is None:
            target = (goal - current_energy) / len(remaining)
        else:
            target = (meal_targets[meal] - current_energy) / remaining.count(meal)
        if target <= 0:
            return None

        used_in_meal = {item["food_id"] for item in meal_items}
        chosen_ids = {item["food_id"] for item in chosen}
        lunch_ids = {item["food_id"] for item in trial if item["meal_type"] == "lunch"}
        enforce_no_ld_repeat = meal == "dinner" and len(candidates) > (
            meal_slot_counts.get("lunch", 0) + meal_slot_counts.get("dinner", 0)
        )
        already_has_taste = bool(
            profile_tastes
            and any(
                set(
                    (attrs_map.get(item.get("vietfood_food_id")) or {}).get("tastes")
                    or ()
                )
                & profile_tastes
                for item in trial
            )
        )

        def candidate_order(row):
            portion = _portion_for_energy(row, target)
            kcal = float(row["kcal_per_100g"]) * portion / 100
            missing_required = sum(
                1 for col in required_columns if row.get(col) is None
            )
            culinary_pen, clinical_pen = _slot_penalties(
                row,
                meal,
                meal_items,
                meal_slot_counts.get(meal, 1),
                profile_conditions,
                attrs_map,
            )
            rule_pressure = 0
            if profile_conditions & {"diabetes", "t2d"}:
                carb_val = _as_float(row.get("carb_per_100g"))
                if carb_val is not None and carb_val * portion / 100 > 55:
                    rule_pressure += 2
            na_val = _as_float(row.get("sodium_mg_per_100g"))
            if profile_conditions & {
                "hypertension",
                "htn",
                "cardiovascular_disease",
                "cvd",
                "kidney_disease",
                "ckd",
            }:
                if na_val is not None and na_val * portion / 100 > 350:
                    rule_pressure += 2
            elif upper_meal_limits and na_val is not None:
                if na_val * portion / 100 > 450:
                    rule_pressure += 1
            dish_tastes = set(
                (attrs_map.get(row.get("vietfood_food_id")) or {}).get("tastes") or ()
            )
            taste_miss = (
                0
                if (
                    profile_tastes
                    and not already_has_taste
                    and (dish_tastes & profile_tastes)
                )
                else 1
            )
            return (
                row["food_id"] not in preferred_ids,
                missing_required,
                culinary_pen,
                clinical_pen,
                taste_miss,
                rule_pressure,
                row["food_id"] in used_dishes,
                row["food_id"] in chosen_ids,
                round(abs(kcal - target)),
                rank[row["food_id"]],
            )

        branch_limit = 8 if len(meal_types) >= 7 and slot >= 2 else 15
        for row in sorted(candidates, key=candidate_order)[:branch_limit]:
            if nodes[0] >= max_nodes:
                break
            if meal_targets is not None and row["food_id"] in used_in_meal:
                continue
            if enforce_no_ld_repeat and row["food_id"] in lunch_ids:
                continue
            portion_g = _portion_for_energy(row, target)
            if (
                meal_targets is not None
                and meal == "breakfast"
                and remaining.count("breakfast") == 1
                and current_energy + float(row["kcal_per_100g"]) * portion_g / 100
                <= meal_targets.get("dinner", 0) * 0.96
            ):
                continue
            candidate_item = {
                **row,
                "food_id": row["food_id"],
                "portion_g": portion_g,
                "meal_type": meal,
                "day_index": day_index,
                "locked": False,
            }
            if upper_day_limits or upper_meal_limits:
                day_trial = [*trial, candidate_item]
                meal_trial = [*meal_items, candidate_item]
                pruned = False
                for col, op, limit in upper_day_limits:
                    vals = [
                        float(it[col]) * float(it["portion_g"]) / 100
                        for it in day_trial
                        if it.get(col) is not None
                    ]
                    if len(vals) == len(day_trial) and _violated(op, sum(vals), limit):
                        pruned = True
                        break
                if not pruned:
                    for col, op, limit in upper_meal_limits:
                        vals = [
                            float(it[col]) * float(it["portion_g"]) / 100
                            for it in meal_trial
                            if it.get(col) is not None
                        ]
                        if len(vals) == len(meal_trial) and _violated(
                            op, sum(vals), limit
                        ):
                            pruned = True
                            break
                if pruned:
                    continue
            chosen.append(candidate_item)
            result = search(slot + 1)
            if result is not None:
                return result
            chosen.pop()
        return None

    result = search(0)
    return result, last_violations


def _validation_for_items(db, profile, items, plan):
    start_date = plan["start_date"]
    if isinstance(start_date, str):
        start_date = date.fromisoformat(start_date)
    rules = rule_repository.enabled_rules(db)
    generation = json.loads(plan.get("generation_json") or "{}")
    goal = _plan_goal(plan, profile) if generation.get("balancedMeals") else None
    return _validate_plan(
        db, profile, items, start_date, plan["duration_days"], rules, goal
    )


def _generation_options(payload):
    return {
        "mealTypes": payload.meal_types,
        "preferDishIds": payload.prefer_dish_ids,
        "excludeDishIds": payload.exclude_dish_ids,
        "maxCookingEffort": payload.max_cooking_effort,
        "seed": payload.seed,
        "energyGoalKcal": payload.energy_goal_kcal,
        "planningMode": payload.planning_mode,
        "balancedMeals": True,
    }


def _run_global_min_fallback(db, profile, payload, goal, enabled_rules, preferred):
    fallback_pool = _fallback_catalog_pool(
        db, set(payload.exclude_dish_ids), payload.max_cooking_effort
    )
    if not fallback_pool:
        return None, None
    _conditions, codes = _condition_codes(profile)
    applicable_rules = [
        rule
        for rule in enabled_rules
        if rule["condition_name"].casefold() == "general"
        or rule["condition_name"].casefold() in codes
    ]
    allergy_codes = set(_json_list(profile.get("allergies")) or []) - {"none"}
    selected, diagnostics = menu_fallback_optimizer.optimize_fallback_menu(
        profile,
        payload.start_date,
        payload.meal_types,
        fallback_pool,
        goal,
        applicable_rules,
        preferred,
        allergy_codes,
    )
    if not selected:
        return None, None
    validation = _validate_plan(
        db,
        profile,
        selected,
        payload.start_date,
        payload.days,
        enabled_rules,
        goal,
    )
    validation["fallbackUsed"] = True
    validation["allergenCaution"] = ALLERGEN_CAUTION_MESSAGE
    validation["errorMetrics"] = diagnostics
    return selected, validation


def _prepare_generated_menu(db, session_id, payload):
    started = time.perf_counter()
    profile = member(db, session_id, payload.member_id)
    consent_service.require(
        db, session_id, profile["household_id"], "store_health_profile"
    )
    goal = payload.energy_goal_kcal or profile.get("energy_target_kcal")
    if not goal:
        raise AppException("PROFILE_INCOMPLETE", "Energy goal is required", 422)

    candidates, rejected = _candidate_pool(
        db,
        profile,
        set(payload.exclude_dish_ids),
        payload.max_cooking_effort,
    )
    fallback_pool = (
        _fallback_catalog_pool(
            db, set(payload.exclude_dish_ids), payload.max_cooking_effort
        )
        if not candidates and payload.planning_mode == "draft"
        else None
    )
    if not candidates and not fallback_pool:
        raise AppException(
            "CONSTRAINT_UNSATISFIABLE",
            "No dish satisfies the available hard constraints and data requirements.",
            422,
            details={
                "violations": rejected[:20],
                "suggestions": [
                    "Add dishes with verified nutrition and allergen data.",
                    "Add sourced enabled health rules for the member's conditions.",
                ],
            },
        )
    enabled_rules = rule_repository.enabled_rules(db)
    goal = float(goal)
    preferred = set(payload.prefer_dish_ids)

    strict_error = None
    if candidates:
        try:
            selected = _select_menu(
                db,
                profile,
                payload.start_date,
                payload.meal_types,
                candidates,
                goal,
                enabled_rules,
                preferred,
                random.Random(payload.seed),
                payload.planning_mode,
            )
            validation = _validate_plan(
                db,
                profile,
                selected,
                payload.start_date,
                payload.days,
                enabled_rules,
                goal,
            )
            if _can_use_validation(validation, payload.planning_mode):
                validation["fallbackUsed"] = False
                return profile, selected, goal, preferred, validation, started
            strict_error = AppException(
                "CONSTRAINT_UNSATISFIABLE",
                "The complete menu failed final hard-constraint validation.",
                422,
                details={"violations": validation["violations"]},
            )
        except AppException as exc:
            if exc.code != "CONSTRAINT_UNSATISFIABLE":
                raise
            strict_error = exc

    if payload.planning_mode == "draft":
        selected, validation = _run_global_min_fallback(
            db, profile, payload, goal, enabled_rules, preferred
        )
        if selected:
            return profile, selected, goal, preferred, validation, started

    if strict_error is not None:
        raise strict_error
    raise AppException(
        "CONSTRAINT_UNSATISFIABLE",
        "No dish satisfies the available hard constraints and data requirements.",
        422,
        details={
            "violations": rejected[:20],
            "suggestions": [
                "Add dishes with verified nutrition and allergen data.",
                "Add sourced enabled health rules for the member's conditions.",
            ],
        },
    )


def _draft_response(payload, profile, selected, goal, validation):
    days = getattr(payload, "days", 1)
    items = [{**item, "menu_item_id": index} for index, item in enumerate(selected, 1)]
    plan = {"start_date": payload.start_date, "duration_days": days}
    return {
        "data": {
            "memberId": payload.member_id,
            "memberName": profile.get("name"),
            "startDate": payload.start_date.isoformat(),
            "energyGoalKcal": goal,
            "planningMode": payload.planning_mode,
            "revision": 0,
            "canUndo": False,
            "validation": validation,
            "days": [
                _day_response(plan, day, items, goal) for day in range(1, days + 1)
            ],
        }
    }


def draft(db, session_id, payload):
    profile, selected, goal, _preferred, validation, _started = _prepare_generated_menu(
        db, session_id, payload
    )
    return _draft_response(payload, profile, selected, goal, validation)


def generate(db, session_id, payload):
    _profile, selected, goal, preferred, validation, started = _prepare_generated_menu(
        db, session_id, payload
    )
    return _save_generated_menu(
        db, session_id, payload, selected, goal, preferred, validation, started
    )


def _selected_from_draft(db, profile, payload):
    allow_fallback = bool(
        payload.planning_mode == "draft" and getattr(payload, "allow_fallback", False)
    )
    selected = []
    for index, item in enumerate(payload.items, 1):
        dish = dish_repository.find(db, item.dish_id)
        if not dish:
            raise AppException("NOT_FOUND", "Menu item not found", 404)
        if dish.get("vietfood_food_id"):
            dish = menu_fallback_optimizer.enrich_dish_nutrition(dish)
        if not allow_fallback:
            issues = _food_issues(profile, dish)
            if issues:
                raise AppException(
                    "CONSTRAINT_UNSATISFIABLE",
                    "The confirmed menu contains an item that does not satisfy "
                    "the profile.",
                    422,
                    details={"violations": issues},
                )
        selected.append(
            {
                **dish,
                "food_id": item.dish_id,
                "portion_g": item.grams,
                "meal_type": item.meal_type,
                "day_index": item.day_index,
                "locked": False,
                "menu_item_id": index,
            }
        )
    return selected


def _draft_plan_for_items(payload, profile, selected, validation):
    response = _draft_response(
        payload, profile, selected, payload.energy_goal_kcal, validation
    )
    plan = response["data"]
    plan["generation_json"] = json.dumps(
        {
            "energyGoalKcal": payload.energy_goal_kcal,
            "planningMode": payload.planning_mode,
            "balancedMeals": True,
            "fallbackUsed": bool(getattr(payload, "allow_fallback", False)),
        }
    )
    plan["start_date"] = payload.start_date
    plan["duration_days"] = 1
    return plan


def _draft_validation(db, profile, payload, selected):
    enabled_rules = rule_repository.enabled_rules(db)
    validation = _validate_plan(
        db,
        profile,
        selected,
        payload.start_date,
        1,
        enabled_rules,
        payload.energy_goal_kcal,
    )
    return validation


def confirm(db, session_id, payload):
    profile = member(db, session_id, payload.member_id)
    consent_service.require(
        db, session_id, profile["household_id"], "store_health_profile"
    )
    allow_fallback = bool(
        payload.planning_mode == "draft" and getattr(payload, "allow_fallback", False)
    )
    selected = _selected_from_draft(db, profile, payload)
    validation = _draft_validation(db, profile, payload, selected)
    if allow_fallback:
        validation["fallbackUsed"] = True
        validation["allergenCaution"] = ALLERGEN_CAUTION_MESSAGE
    elif not _can_use_validation(validation, payload.planning_mode):
        raise AppException(
            "CONSTRAINT_UNSATISFIABLE",
            "The confirmed menu failed final hard-constraint validation.",
            422,
            details={"violations": validation["violations"]},
        )
    generation = MenuGenerateInput(
        member_id=payload.member_id,
        start_date=payload.start_date,
        energy_goal_kcal=payload.energy_goal_kcal,
        planning_mode=payload.planning_mode,
        meals_per_day=sorted({item.meal_type for item in payload.items}),
    )
    return _save_generated_menu(
        db,
        session_id,
        generation,
        selected,
        payload.energy_goal_kcal,
        set(),
        validation,
        time.perf_counter(),
    )


def preview(db, payload):
    profile = {"health_conditions": [], "allergies": []}
    candidates, _ = _candidate_pool(db, profile, set(), None)
    goal = payload.energy_goal_kcal
    selected = _select_menu(
        db,
        profile,
        payload.start_date,
        tuple(MAIN_MEAL_COUNTS),
        candidates,
        goal,
        [],
        set(),
        random.Random(),
        "draft",
    )
    items = [dict(item, menu_item_id=index) for index, item in enumerate(selected, 1)]
    return {
        "data": {
            "startDate": payload.start_date.isoformat(),
            "energyGoalKcal": goal,
            "days": [_day_response({"start_date": payload.start_date}, 1, items, goal)],
        }
    }


def _select_menu(
    db, profile, start_date, meal_types, candidates, goal, rules, preferred, rng, mode
):
    meal_targets = _meal_targets(meal_types, goal)
    layouts = sorted(
        product(*(MAIN_MEAL_COUNTS.get(meal, (1,)) for meal in meal_types)),
        key=lambda counts: (sum(counts), counts),
    )
    required_columns = _required_rule_columns(profile, rules)
    pools = [candidates]
    if required_columns:
        complete = [
            row
            for row in candidates
            if all(row.get(col) is not None for col in required_columns)
        ]
        if complete and len(complete) < len(candidates):
            pools = [complete, candidates]
    violations = []
    for pool in pools:
        for counts in layouts:
            if max(counts) > len(pool):
                continue
            slots = [
                meal for meal, count in zip(meal_types, counts) for _ in range(count)
            ]
            selected, issues = _search_day(
                db,
                profile,
                start_date,
                1,
                slots,
                pool,
                [],
                set(),
                preferred,
                goal,
                rules,
                rng,
                mode,
                meal_targets,
                max_nodes=MAX_SEARCH_NODES // len(layouts),
            )
            if selected is not None:
                return selected
            if not violations:
                violations = issues
    raise AppException(
        "CONSTRAINT_UNSATISFIABLE",
        "Không tìm được thực đơn đạt số món và tổng calo với danh mục hiện có.",
        422,
        details={
            "violations": violations
            or ["Không đủ tổ hợp món và khẩu phần phù hợp với mức calo đã nhập."],
        },
    )


def _save_generated_menu(
    db, session_id, payload, selected, goal, preferred, validation, started
):
    score = _soft_score(selected, goal, preferred, payload.max_cooking_effort)
    options = _generation_options(payload)
    options["energyGoalKcal"] = goal
    fallback_used = bool(validation.get("fallbackUsed"))
    if fallback_used:
        options["fallbackUsed"] = True
    plan_id = menu_plan_repository.create(
        db,
        payload.member_id,
        payload.start_date,
        payload.days,
        json.dumps(validation),
        score["total"],
        json.dumps(score),
        json.dumps(options),
    )
    for item_row in selected:
        menu_plan_repository.add_item(
            db,
            plan_id,
            item_row["food_id"],
            item_row["meal_type"],
            item_row["portion_g"],
            item_row["day_index"],
        )
    return {
        "data": detail(db, session_id, plan_id),
        "meta": {
            "generationMs": round((time.perf_counter() - started) * 1000),
            "algorithm": (
                "global-min-branch-and-bound+exact-simplex-lp"
                if fallback_used
                else "weighted-meal-targets+portion-scaling+backtracking"
            ),
        },
    }


def list_plans(db, session_id, member_id, limit, cursor):
    if member_id is not None:
        member(db, session_id, member_id)
    rows, next_cursor = menu_plan_repository.list_owned(
        db, session_id, member_id, limit, cursor
    )
    return {
        "data": [
            {
                "planId": row["menu_plan_id"],
                "memberId": row["member_id"],
                "startDate": _iso(row["start_date"]),
                "days": row["duration_days"],
                "hardConstraintsPassed": bool(
                    json.loads(row.get("validation_json") or "{}").get(
                        "hardConstraintsPassed", False
                    )
                ),
                "createdAt": _iso(row["created_at"]),
            }
            for row in rows
        ],
        "meta": {"nextCursor": next_cursor},
    }


def _snapshot(plan, items):
    return {
        "member_id": plan["member_id"],
        "start_date": _iso(plan["start_date"]),
        "duration_days": plan["duration_days"],
        "status": plan["status"],
        "revision": plan["revision"],
        "validation_json": plan.get("validation_json"),
        "soft_score": plan.get("soft_score"),
        "soft_score_json": plan.get("soft_score_json"),
        "generation_json": plan.get("generation_json"),
        "items": [
            {
                "menu_item_id": row["menu_item_id"],
                "food_id": row["food_id"],
                "meal_type": row["meal_type"],
                "portion_g": row["portion_g"],
                "day_index": row["day_index"],
                "locked": bool(row.get("locked")),
            }
            for row in items
        ],
    }


def _save_revision(db, plan, items):
    menu_plan_repository.save_revision(
        db,
        plan["menu_plan_id"],
        plan["revision"],
        json.dumps(_snapshot(plan, items), default=str),
    )


def _advance_revision(db, plan, profile, updated_items, generation):
    validation = _validation_for_items(db, profile, updated_items, plan)
    if not _can_use_validation(validation, generation.get("planningMode", "verified")):
        raise AppException(
            "HARD_CONSTRAINT_VIOLATION",
            "The updated menu does not satisfy all hard constraints.",
            422,
            details={"violations": validation["violations"]},
        )
    preferred = set(generation.get("preferDishIds", []))
    score = _soft_score(
        updated_items,
        _plan_goal(plan, profile),
        preferred,
        generation.get("maxCookingEffort"),
    )
    menu_plan_repository.update_plan(
        db,
        plan["menu_plan_id"],
        plan["revision"] + 1,
        json.dumps(validation),
        score["total"],
        json.dumps(score),
        json.dumps(generation),
    )
    return validation, score


def _get_plan_and_profile(db, session_id, plan_id, lock=False):
    plan = menu_plan_repository.find_owned(db, plan_id, session_id, lock=lock)
    if not plan:
        raise AppException("NOT_FOUND", "Menu plan not found", 404)
    profile = member(db, session_id, plan["member_id"])
    return plan, profile


def _replace_day_item(items, item_id, replacement):
    return [replacement if row["menu_item_id"] == item_id else row for row in items]


def _alternatives_for(db, profile, plan, all_items, current, limit, enabled_rules=None):
    day_index = current["day_index"]
    day_date = plan["start_date"]
    if isinstance(day_date, str):
        day_date = date.fromisoformat(day_date)
    day_date += timedelta(days=day_index - 1)
    generation = json.loads(plan.get("generation_json") or "{}")
    excluded = set(generation.get("excludeDishIds", []))
    candidates, _ = _candidate_pool(
        db, profile, excluded | {current["food_id"]}, generation.get("maxCookingEffort")
    )
    current_day = [row for row in all_items if row["day_index"] == day_index]
    energy_goal = _plan_goal(plan, profile) if generation.get("balancedMeals") else None
    old_totals = _nutrition_totals(current_day)
    old_score = _soft_score(
        all_items,
        _plan_goal(plan, profile),
        set(generation.get("preferDishIds", [])),
        generation.get("maxCookingEffort"),
    )["total"]
    required_columns = _required_rule_columns(profile, enabled_rules)
    choices = []
    for dish in candidates:
        if dish.get("category") != current.get("category"):
            continue
        replacement = dict(current)
        replacement.update(dish)
        replacement["food_id"] = dish["food_id"]
        replacement["portion_g"] = _portion_for_energy(
            dish, _item_nutrition(current)["energyKcal"]
        )
        changed = _replace_day_item(all_items, current["menu_item_id"], replacement)
        day_rows = [row for row in changed if row["day_index"] == day_index]
        violations, _ = _validate_day(
            db, profile, day_rows, day_date, enabled_rules, energy_goal
        )
        if not _can_use_validation(
            {"hardConstraintsPassed": not violations, "violations": violations},
            generation.get("planningMode", "verified"),
        ):
            continue
        new_totals = _nutrition_totals(day_rows)
        new_score = _soft_score(
            changed,
            _plan_goal(plan, profile),
            set(generation.get("preferDishIds", [])),
            generation.get("maxCookingEffort"),
        )["total"]
        sodium_delta = (
            round(new_totals["sodiumMg"] - old_totals["sodiumMg"], 2)
            if new_totals["sodiumMg"] is not None and old_totals["sodiumMg"] is not None
            else None
        )
        reason = "Cùng nhóm món; khẩu phần được tính lại theo năng lượng món cũ."
        if sodium_delta is not None and sodium_delta < 0:
            reason = "Cùng nhóm món, lượng natri tính được thấp hơn món cũ."
        missing_required = sum(1 for col in required_columns if dish.get(col) is None)
        choices.append(
            (
                missing_required,
                {
                    "dishId": dish["food_id"],
                    "name": dish["name"],
                    "grams": replacement["portion_g"],
                    "nutrition": _item_nutrition(replacement),
                    "source": {
                        "name": dish.get("source_name"),
                        "url": dish.get("source_url"),
                    },
                    "nutritionDelta": {
                        "energyKcal": (
                            round(
                                new_totals["energyKcal"] - old_totals["energyKcal"],
                                2,
                            )
                            if new_totals["energyKcal"] is not None
                            and old_totals["energyKcal"] is not None
                            else None
                        ),
                        "sodiumMg": sodium_delta,
                    },
                    "softScoreDelta": round(new_score - old_score, 2),
                    "reason": reason,
                },
            )
        )
    choices.sort(key=lambda item: (item[0], -item[1]["softScoreDelta"]))
    if choices or not generation.get("fallbackUsed"):
        return [item[1] for item in choices[:limit]]

    # Fallback alternatives ranked by minimum allergen + texture + kcal error
    fallback_pool = _fallback_catalog_pool(
        db, excluded | {current["food_id"]}, generation.get("maxCookingEffort")
    )
    allergy_codes = set(_json_list(profile.get("allergies")) or []) - {"none"}
    profile_tex = profile.get("texture_requirements")
    target_kcal = _item_nutrition(current)["energyKcal"] or 250.0
    fb_choices = []
    for dish in fallback_pool:
        alg_err = menu_fallback_optimizer.dish_allergen_error(allergy_codes, dish)
        tex_err = menu_fallback_optimizer.dish_texture_error(profile_tex, dish)
        cat_miss = 0 if dish.get("category") == current.get("category") else 1
        replacement = dict(current)
        replacement.update(dish)
        replacement["food_id"] = dish["food_id"]
        replacement["portion_g"] = _portion_for_energy(dish, target_kcal)
        rep_nut = _item_nutrition(replacement)
        kcal_diff = abs((rep_nut["energyKcal"] or 0.0) - target_kcal)
        fb_choices.append(
            (
                (alg_err, tex_err, cat_miss, kcal_diff),
                {
                    "dishId": dish["food_id"],
                    "name": dish["name"],
                    "grams": replacement["portion_g"],
                    "nutrition": rep_nut,
                    "source": {
                        "name": dish.get("source_name"),
                        "url": dish.get("source_url"),
                    },
                    "nutritionDelta": {
                        "energyKcal": round(
                            (rep_nut["energyKcal"] or 0.0) - target_kcal, 2
                        ),
                        "sodiumMg": None,
                    },
                    "softScoreDelta": 0.0,
                    "reason": (
                        "Phương án dự phòng tối thiểu hóa sai số "
                        "dị nguyên và năng lượng."
                    ),
                },
            )
        )
    fb_choices.sort(key=lambda item: item[0])
    return [item[1] for item in fb_choices[:limit]]


def alternatives(db, session_id, plan_id, item_id, limit):
    plan, profile = _get_plan_and_profile(db, session_id, plan_id)
    items = menu_plan_repository.items(db, plan_id)
    current = next((row for row in items if row["menu_item_id"] == item_id), None)
    if not current:
        raise AppException("NOT_FOUND", "Menu item not found", 404)
    rules = rule_repository.enabled_rules(db)
    return {"data": _alternatives_for(db, profile, plan, items, current, limit, rules)}


def draft_alternatives(db, session_id, payload, limit=5):
    profile = member(db, session_id, payload.member_id)
    selected = _selected_from_draft(db, profile, payload)
    validation = _draft_validation(db, profile, payload, selected)
    plan = _draft_plan_for_items(payload, profile, selected, validation)
    current = next(
        (item for item in selected if item["menu_item_id"] == payload.item_id), None
    )
    if not current:
        raise AppException("NOT_FOUND", "Menu item not found", 404)
    rules = rule_repository.enabled_rules(db)
    return {
        "data": _alternatives_for(db, profile, plan, selected, current, limit, rules)
    }


def export_draft(db, session_id, payload):
    from fastapi.responses import Response

    profile = member(db, session_id, payload.member_id)
    selected = _selected_from_draft(db, profile, payload)
    validation = _draft_validation(db, profile, payload, selected)
    plan = _draft_plan_for_items(payload, profile, selected, validation)
    content = _pdf_export(plan, "large", True)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="thuc-don-nhap-{payload.start_date}.pdf"'
            )
        },
    )


def change_item(db, session_id, plan_id, item_id, payload):
    plan, profile = _get_plan_and_profile(db, session_id, plan_id, lock=True)
    items = menu_plan_repository.items(db, plan_id)
    current = next((row for row in items if row["menu_item_id"] == item_id), None)
    if not current:
        raise AppException("NOT_FOUND", "Menu item not found", 404)
    dish = dish_repository.find(db, payload.dish_id)
    if not dish:
        raise AppException("NOT_FOUND", "Dish not found", 404)
    replacement = dict(current)
    replacement.update(dish)
    replacement["food_id"] = payload.dish_id
    replacement["portion_g"] = payload.grams
    updated = _replace_day_item(items, item_id, replacement)
    validation = _validation_for_items(db, profile, updated, plan)
    generation = json.loads(plan.get("generation_json") or "{}")
    if not _can_use_validation(validation, generation.get("planningMode", "verified")):
        suggestions = _alternatives_for(
            db,
            profile,
            plan,
            items,
            current,
            3,
            rule_repository.enabled_rules(db),
        )
        raise AppException(
            "HARD_CONSTRAINT_VIOLATION",
            "The replacement violates hard constraints.",
            422,
            details={
                "violations": validation["violations"],
                "alternatives": suggestions,
            },
        )
    _save_revision(db, plan, items)
    menu_plan_repository.update_item(
        db, plan_id, item_id, payload.dish_id, payload.grams
    )
    validation, score = _advance_revision(db, plan, profile, updated, generation)
    day_items = [row for row in updated if row["day_index"] == current["day_index"]]
    return {
        "data": {
            "item": _item_output(replacement),
            "dayTotals": _nutrition_totals(day_items),
            "validation": validation,
            "revision": plan["revision"] + 1,
            "canUndo": True,
        }
    }


def lock_item(db, session_id, plan_id, item_id, locked):
    _plan, _profile = _get_plan_and_profile(db, session_id, plan_id, lock=True)
    current = menu_plan_repository.item(db, plan_id, item_id)
    if not current:
        raise AppException("NOT_FOUND", "Menu item not found", 404)
    if bool(current["locked"]) != locked:
        menu_plan_repository.set_locked(db, plan_id, item_id, locked)
    return {"data": {"itemId": item_id, "locked": locked}}


def _target_items(plan, items, payload):
    start = plan["start_date"]
    if isinstance(start, str):
        start = date.fromisoformat(start)
    target_date = payload.date
    if payload.scope == "all_unlocked":
        return [item for item in items if not item["locked"]]
    if payload.scope == "item":
        return [item for item in items if item["menu_item_id"] == payload.item_id]
    if payload.scope in {"day", "meal"}:
        if target_date < start or target_date >= start + timedelta(
            days=plan["duration_days"]
        ):
            raise AppException("VALIDATION_ERROR", "date is outside the plan", 422)
        day_index = (target_date - start).days + 1
        return [
            item
            for item in items
            if item["day_index"] == day_index
            and not item["locked"]
            and (payload.scope != "meal" or item["meal_type"] == payload.meal_type)
        ]
    return []


def regenerate(db, session_id, plan_id, payload):
    plan, profile = _get_plan_and_profile(db, session_id, plan_id, lock=True)
    current_items = menu_plan_repository.items(db, plan_id)
    targets = _target_items(plan, current_items, payload)
    if payload.scope == "item":
        if not targets:
            raise AppException("NOT_FOUND", "Menu item not found", 404)
        locked = next((row for row in targets if row["locked"]), None)
        if locked:
            raise AppException("CONFLICT", "A locked item cannot be regenerated", 409)
    if not targets:
        raise AppException(
            "CONSTRAINT_UNSATISFIABLE",
            "There are no unlocked items in the requested scope.",
            422,
        )
    generation = json.loads(plan.get("generation_json") or "{}")
    goal = _plan_goal(plan, profile)
    if not goal:
        raise AppException("PROFILE_INCOMPLETE", "Energy goal is required", 422)
    if payload.seed is not None:
        generation["seed"] = payload.seed
    rng = random.Random(generation.get("seed"))
    candidates, rejected = _candidate_pool(
        db,
        profile,
        set(generation.get("excludeDishIds", [])),
        generation.get("maxCookingEffort"),
    )
    if not candidates:
        raise AppException(
            "CONSTRAINT_UNSATISFIABLE",
            "No eligible replacement dishes are available.",
            422,
            details={"violations": rejected[:20]},
        )
    rules = rule_repository.enabled_rules(db)
    target_ids = {row["menu_item_id"] for row in targets}
    replacements = {}
    failure_details = []
    for day_index in sorted({row["day_index"] for row in targets}):
        day_targets = [row for row in targets if row["day_index"] == day_index]
        fixed = [
            row
            for row in current_items
            if row["day_index"] == day_index and row["menu_item_id"] not in target_ids
        ]
        meal_types = [row["meal_type"] for row in day_targets]
        meal_targets = (
            _meal_targets(meal_types + [row["meal_type"] for row in fixed], float(goal))
            if generation.get("balancedMeals")
            else None
        )
        day_date = plan["start_date"]
        if isinstance(day_date, str):
            day_date = date.fromisoformat(day_date)
        day_date += timedelta(days=day_index - 1)
        selected, violations = _search_day(
            db,
            profile,
            day_date,
            day_index,
            meal_types,
            candidates,
            fixed,
            {row["food_id"] for row in fixed},
            set(generation.get("preferDishIds", [])),
            float(goal),
            rules,
            rng,
            generation.get("planningMode", "verified"),
            meal_targets,
        )
        if selected is None:
            failure_details.extend(violations)
            raise AppException(
                "CONSTRAINT_UNSATISFIABLE",
                "Locked and unchanged items prevent a safe regeneration.",
                422,
                details={"violations": failure_details[:30]},
            )
        for target, selected_item in zip(day_targets, selected):
            replacements[target["menu_item_id"]] = selected_item

    updated = [
        {
            **item,
            **replacements.get(item["menu_item_id"], {}),
            "menu_item_id": item["menu_item_id"],
            "locked": item["locked"],
        }
        for item in current_items
    ]
    validation = _validation_for_items(db, profile, updated, plan)
    if not _can_use_validation(validation, generation.get("planningMode", "verified")):
        raise AppException(
            "CONSTRAINT_UNSATISFIABLE",
            "The regenerated plan failed final hard-constraint validation.",
            422,
            details={"violations": validation["violations"]},
        )
    _save_revision(db, plan, current_items)
    for item_id, selected_item in replacements.items():
        menu_plan_repository.update_item(
            db,
            plan_id,
            item_id,
            selected_item["food_id"],
            selected_item["portion_g"],
        )
    _advance_revision(db, plan, profile, updated, generation)
    return {
        "data": detail(db, session_id, plan_id),
        "meta": {"regeneratedItems": len(replacements)},
    }


def undo(db, session_id, plan_id, steps):
    plan, _profile = _get_plan_and_profile(db, session_id, plan_id, lock=True)
    target_revision = plan["revision"] - steps
    snapshot_row = (
        menu_plan_repository.get_revision(db, plan_id, target_revision)
        if target_revision >= 1
        else None
    )
    if not snapshot_row:
        raise AppException("NOTHING_TO_UNDO", "No earlier menu revision", 409)
    snapshot = json.loads(snapshot_row["snapshot_json"])
    old_items = menu_plan_repository.items(db, plan_id)
    current_locks = {row["menu_item_id"]: bool(row["locked"]) for row in old_items}
    for item in snapshot["items"]:
        if item["menu_item_id"] in current_locks:
            item["locked"] = current_locks[item["menu_item_id"]]
    menu_plan_repository.restore_plan(db, plan_id, snapshot)
    menu_plan_repository.replace_items(db, plan_id, snapshot["items"])
    menu_plan_repository.delete_revisions_from(db, plan_id, target_revision)
    return {"data": detail(db, session_id, plan_id)}


def validate(db, session_id, plan_id):
    plan, profile = _get_plan_and_profile(db, session_id, plan_id)
    items = menu_plan_repository.items(db, plan_id)
    result = _validation_for_items(db, profile, items, plan)
    return {
        "data": {
            **result,
            "checkedAt": datetime.now(UTC).isoformat(),
            "rulesetVersion": result["rulesetVersion"],
            "profileVersion": profile.get("profile_version", 1),
            "violations": result["violations"],
        }
    }


def delete(db, session_id, plan_id):
    plan = menu_plan_repository.find_owned(db, plan_id, session_id, lock=True)
    if not plan:
        raise AppException("NOT_FOUND", "Menu plan not found", 404)
    menu_plan_repository.delete(db, plan_id)


def _export_lines(plan, include_nutrition):
    lines = [f"NutriPlan - Thực đơn ngày {plan['startDate']}"]
    lines.append(f"Phiên bản: {plan['revision']}")
    if plan.get("energyGoalKcal") is not None:
        lines.append(f"Mục tiêu năng lượng: {plan['energyGoalKcal']:g} kcal/ngày")
    if not plan.get("validation", {}).get("hardConstraintsPassed", False):
        lines.append("BẢN DỰ THẢO - Chưa xác nhận phù hợp bệnh lý.")
    for day in plan["days"]:
        lines.append("")
        lines.append(f"Ngày {day['date']}")
        lines.append(f"Tổng năng lượng: {day['dayTotals']['energyKcal']} kcal")
        for meal in day["meals"]:
            lines.append(f"  {MEAL_LABELS.get(meal['mealType'], meal['mealType'])}")
            for item in meal["items"]:
                lines.append(
                    f"    {item['name']} - {item['grams']:g} g"
                    + (" (đã khóa)" if item["locked"] else "")
                )
                if include_nutrition:
                    nutrition = item["nutrition"]
                    lines.append(
                        f"      Năng lượng: {nutrition['energyKcal']} kcal; "
                        f"Natri: {nutrition['sodiumMg']} mg"
                    )
    lines.extend(
        [
            "",
            "Thông tin hỗ trợ, không thay thế tư vấn của bác sĩ.",
        ]
    )
    return lines


def _html_export(plan, include_nutrition, font_scale):
    sizes = {"normal": "1rem", "large": "1.25rem", "xlarge": "1.5rem"}
    lines = _export_lines(plan, include_nutrition)
    body = "\n".join(f"<p>{html.escape(line)}</p>" for line in lines)
    return (
        '<!doctype html><html lang="vi"><meta charset="utf-8">'
        f"<title>Thực đơn {html.escape(plan['startDate'])}</title>"
        f'<body style="font-family:Arial,sans-serif;font-size:{sizes[font_scale]}">'
        f"{body}</body></html>"
    )


def _pdf_text_hex(value):
    return value.encode("utf-16-be").hex().upper()


def _pdf_number(value, suffix=""):
    if value is None:
        return "—"
    return f"{value:g}{suffix}"


def _pdf_table_rows(plan, include_nutrition):
    rows = []
    for day in plan["days"]:
        for meal in day["meals"]:
            meal_label = MEAL_LABELS.get(meal["mealType"], meal["mealType"])
            for item in meal["items"]:
                nutrition = item.get("nutrition") or {}
                rows.append(
                    [
                        meal_label,
                        item["name"] + (" (đã khóa)" if item["locked"] else ""),
                        _pdf_number(item.get("grams"), " g"),
                        _pdf_number(
                            nutrition.get("energyKcal") if include_nutrition else None,
                            " kcal",
                        ),
                        _pdf_number(
                            nutrition.get("sodiumMg") if include_nutrition else None,
                            " mg",
                        ),
                    ]
                )
    return rows


def _pdf_wrap(value, max_chars):
    words = str(value).split()
    lines = []
    current = ""
    for word in words or [""]:
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > max_chars:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current or not lines:
        lines.append(current)
    return lines


def _pdf_tounicode(texts):
    codes = sorted(
        {ord(char) for text in texts for char in text if ord(char) <= 0xFFFF}
    )
    mappings = "\n".join(f"<{code:04X}> <{code:04X}>" for code in codes)
    cmap = (
        "/CIDInit /ProcSet findresource begin\n"
        "12 dict begin\nbegincmap\n/CIDSystemInfo\n"
        "<< /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def\n"
        "/CMapName /NutriPlan-UCS def\n/CMapType 2 def\n"
        "1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
        f"{len(codes)} beginbfchar\n{mappings}\nendbfchar\n"
        "endcmap\nCMapName currentdict /CMap defineresource pop\nend\nend"
    )
    return cmap.encode("ascii")


def _pdf_export(plan_or_lines, font_scale, include_nutrition=True):
    font_size = {"normal": 11, "large": 14, "xlarge": 18}[font_scale]
    line_height = font_size + 5
    is_plan = isinstance(plan_or_lines, dict)
    if not is_plan:
        lines = plan_or_lines
        plan = {
            "startDate": "",
            "revision": 1,
            "energyGoalKcal": None,
            "days": [],
        }
    else:
        plan = plan_or_lines
        lines = _export_lines(plan, include_nutrition)

    if is_plan:
        title = f"NutriPlan - Thực đơn ngày {plan['startDate']}"
        member = plan.get("memberName") or "Thành viên"
        metadata = [
            title,
            f"Thành viên: {member}",
            f"Phiên bản: {plan['revision']}",
        ]
        if plan.get("energyGoalKcal") is not None:
            metadata.append(
                f"Mục tiêu năng lượng: {plan['energyGoalKcal']:g} kcal/ngày"
            )
        if not plan.get("validation", {}).get("hardConstraintsPassed", False):
            metadata.append("BẢN DỰ THẢO - Chưa xác nhận phù hợp bệnh lý.")
        rows = _pdf_table_rows(plan, include_nutrition)
    else:
        title = lines[0] if lines else "NutriPlan"
        metadata = lines
        rows = []

    all_texts = metadata + ["Bữa ăn", "Món ăn", "Khẩu phần", "Năng lượng", "Natri"]
    all_texts.extend(text for row in rows for text in row)
    all_texts.extend(["Thông tin hỗ trợ, không thay thế tư vấn của bác sĩ."])
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",
        b"<< /Type /Font /Subtype /Type0 /BaseFont /DejaVuSans "
        b"/Encoding /Identity-H /DescendantFonts [4 0 R] /ToUnicode 5 0 R >>",
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /DejaVuSans "
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> "
        b"/DW 1000 >>",
        b"",
    ]
    page_ids = []
    pages = []
    if rows:
        column_widths = [75, 215, 75, 75, 75]
        headers = ["Bữa ăn", "Món ăn", "Khẩu phần", "Năng lượng", "Natri"]
        pages = [[]]
        current_height = 0
        for row in rows:
            wrapped = [
                _pdf_wrap(cell, max(8, int(width / (font_size * 0.52))))
                for cell, width in zip(row, column_widths)
            ]
            row_height = (
                max(len(cell_lines) for cell_lines in wrapped) * line_height + 8
            )
            if current_height and current_height + row_height > 580:
                pages.append([])
                current_height = 0
            pages[-1].append((row, wrapped, row_height))
            current_height += row_height
    else:
        pages = [
            [([line], [_pdf_wrap(line, 75)], line_height + 8) for line in metadata]
        ]

    for page_index, page_rows in enumerate(pages):
        commands = []
        y = 800
        if page_index == 0:
            commands.extend(
                [
                    "q 0.16 0.25 0.20 rg 36 774 523 34 re f Q",
                    f"BT /F1 {font_size + 4} Tf 1 0 0 1 48 787 Tm "
                    f"<{_pdf_text_hex(title)}> Tj ET",
                ]
            )
            y = 752
            for line in metadata[1:]:
                commands.append(
                    f"BT /F1 {font_size - 1} Tf 1 0 0 1 36 {y} Tm "
                    f"<{_pdf_text_hex(line)}> Tj ET"
                )
                y -= line_height
            y -= 8
        else:
            commands.append(
                f"BT /F1 {font_size + 2} Tf 1 0 0 1 36 800 Tm "
                f"<{_pdf_text_hex(title)}> Tj ET"
            )
            y = 770
        if rows:
            table_x = 36
            table_width = sum(column_widths)
            header_height = line_height + 10
            commands.append(
                f"q 0.90 0.94 0.92 rg {table_x} {y - header_height} "
                f"{table_width} {header_height} re f Q"
            )
            x = table_x
            for width in column_widths:
                commands.append(f"{x:g} {y:g} m {x:g} {y - header_height:g} l S")
                x += width
            commands.append(f"{x:g} {y:g} m {x:g} {y - header_height:g} l S")
            for index, header in enumerate(headers):
                x = table_x + sum(column_widths[:index]) + 5
                commands.append(
                    f"BT /F1 {font_size - 1} Tf 1 0 0 1 {x:g} {y - font_size - 3:g} Tm "
                    f"<{_pdf_text_hex(header)}> Tj ET"
                )
            y -= header_height
            for row, wrapped, row_height in page_rows:
                commands.append(
                    f"{table_x:g} {y:g} m {table_x + table_width:g} {y:g} l S"
                )
                x = table_x
                for width in column_widths:
                    commands.append(f"{x:g} {y:g} m {x:g} {y - row_height:g} l S")
                    x += width
                commands.append(f"{x:g} {y:g} m {x:g} {y - row_height:g} l S")
                for index, cell_lines in enumerate(wrapped):
                    cell_x = table_x + sum(column_widths[:index]) + 5
                    for line_index, cell_line in enumerate(cell_lines):
                        commands.append(
                            f"BT /F1 {font_size - 1} Tf 1 0 0 1 {cell_x:g} "
                            f"{y - font_size - 3 - line_index * line_height:g} Tm "
                            f"<{_pdf_text_hex(cell_line)}> Tj ET"
                        )
                y -= row_height
            commands.append(f"{table_x:g} {y:g} m {table_x + table_width:g} {y:g} l S")
        commands.append(
            f"BT /F1 {font_size - 1} Tf 1 0 0 1 36 42 Tm "
            f"<{_pdf_text_hex('Thông tin hỗ trợ, không thay thế tư vấn của bác sĩ.')}> "
            "Tj ET"
        )
        stream = "\n".join(commands).encode("ascii")
        page_id = len(objects) + 1
        content_id = page_id + 1
        page_ids.append(page_id)
        objects.extend(
            [
                (
                    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                    f"/Resources << /Font << /F1 3 0 R >> >> "
                    f"/Contents {content_id} 0 R >>"
                ).encode("ascii"),
                b"<< /Length "
                + str(len(stream)).encode("ascii")
                + b" >>\nstream\n"
                + stream
                + b"\nendstream",
            ]
        )
    objects[1] = (
        f"<< /Type /Pages /Kids [{' '.join(f'{item} 0 R' for item in page_ids)}] "
        f"/Count {len(page_ids)} >>"
    ).encode("ascii")
    unicode_map = _pdf_tounicode(all_texts)
    objects[4] = (
        b"<< /Length "
        + str(len(unicode_map)).encode("ascii")
        + b" >>\nstream\n"
        + unicode_map
        + b"\nendstream"
    )
    output = bytearray(b"%PDF-1.4\n")
    if any("BẢN DỰ THẢO" in text or "BAN DU THAO" in text for text in all_texts):
        output.extend(b"% BAN DU THAO\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(output)


def export(db, session_id, plan_id, output_format, font_scale, include_nutrition):
    from fastapi.responses import Response

    validation = validate(db, session_id, plan_id)["data"]
    plan = detail(db, session_id, plan_id)
    saved_val = plan.get("validation") or {}
    fallback_used = bool(saved_val.get("fallbackUsed"))
    plan["validation"] = {
        **validation,
        **({"fallbackUsed": True} if fallback_used else {}),
    }
    if not fallback_used and not _can_use_validation(
        validation, plan.get("planningMode", "verified")
    ):
        raise AppException(
            "PLAN_INVALID",
            "Menu plan does not satisfy current hard constraints.",
            409,
            details={"violations": validation["violations"]},
        )
    filename = f"thuc-don-{plan['startDate']}.{output_format}"
    if output_format == "html":
        content = _html_export(plan, include_nutrition, font_scale)
        media_type = "text/html; charset=utf-8"
    else:
        content = _pdf_export(plan, font_scale, include_nutrition)
        media_type = "application/pdf"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

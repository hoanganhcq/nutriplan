"""Build valid household options; ask the local model to choose a menu."""

import json
from datetime import datetime, timedelta, timezone
from itertools import product

from app.core.exceptions import AppException
from app.repositories import dish_repository
from app.services import (
    consent_service,
    local_explanation,
    meal_guidance,
    nutrition_service,
    vietfood,
)
from app.services.ownership import member

TODAY_ZONE = timezone(timedelta(hours=7))
MEAL_SHARES = {"breakfast": 0.35, "lunch": 0.4, "dinner": 0.25}
TASTE_NAMES = {
    "sour": "sour",
    "chua": "sour",
    "spicy": "spicy",
    "cay": "spicy",
    "sweet": "sweet",
    "ngọt": "sweet",
    "mặn": "salty",
    "salty": "salty",
    "bitter": "bitter",
    "đắng": "bitter",
}
ALLERGY_NAMES = {
    "milk": "sữa",
    "egg": "trứng",
    "peanut": "đậu phộng",
    "tree_nut": "hạt cây",
    "soy": "đậu nành",
    "wheat": "lúa mì",
    "fish": "cá",
    "shellfish": "hải sản có vỏ",
}


def _allowed(profile, candidate, household_allergies):
    statuses = candidate["allergens"]
    if any(statuses.get(code) == "contains" for code in household_allergies):
        return False
    if any(
        statuses.get(code) != "absent_in_recipe"
        for code in profile["selected_allergies"]
    ):
        return False
    texture = profile.get("texture_requirements")
    return not texture or texture == "normal" or candidate["texture"] == texture


def _food_score(profile, candidate):
    values = candidate["nutrition"]["values"]
    est = (
        nutrition_service._load_estimates()
        .get("foods", {})
        .get(candidate.get("vietfood_id"), {})
    )
    portions = candidate["grams"] / 100
    conditions = profile["selected_conditions"]
    name_l = (candidate.get("name") or "").lower()
    health = 0.0
    if (profile.get("age") or 0) >= 18:
        if conditions & {"hypertension", "cardiovascular_disease", "kidney_disease"}:
            sodium = values["sodium_mg"]
            est_na = est.get("sodium_mg", {}).get("value")
            if sodium is not None:
                health += 1 / (1 + sodium * portions / 300)
            elif est_na is not None:
                health += 0.85 / (1 + est_na * portions / 300)
            else:
                health += -0.4
        if "cardiovascular_disease" in conditions:
            saturated = values["sat_fat_g"]
            est_sf = est.get("sat_fat_g", {}).get("value")
            if saturated is not None:
                health += 1 / (1 + saturated * portions / 2)
            elif est_sf is not None:
                health += 0.85 / (1 + est_sf * portions / 2)
            else:
                health += -0.35
            offal_or_fried = (
                "óc ",
                "bầu dục",
                "gan ",
                "lòng ",
                "dạ dày",
                "mề ",
                "tim ",
                "tai lợn",
                "chiên",
                "rán",
            )
            if any(k in name_l for k in offal_or_fried):
                health -= 0.8
        if "diabetes" in conditions:
            added = values["added_sugar_g"]
            sugar = values["sugar_g"]
            est_added = est.get("added_sugar_g", {}).get("value")
            if added is not None:
                health += 1 / (1 + added * portions / 5)
            elif est_added is not None:
                health += 0.9 / (1 + est_added * portions / 5)
            elif sugar is not None:
                health += 0.8 / (1 + sugar * portions / 8)
            else:
                health += -0.2
            if values["fiber_g"] is not None:
                health += min(values["fiber_g"] * portions, 6) / 12
            if any(k in name_l for k in ("coca", "nước mía", "bọc đường", "chè ")):
                health -= 1.0
    taste = len(profile["selected_tastes"].intersection(candidate["tastes"]))
    return health, taste


def _options(pool, profiles, meal_type, excluded_ids=frozenset()):
    def rank(candidate):
        scores = [_food_score(profile, candidate) for profile in profiles]
        return (
            candidate["id"] in excluded_ids,
            -sum(score[0] for score in scores),
            -sum(score[1] for score in scores),
            candidate["id"],
        )

    ranked = sorted(pool, key=rank)
    if meal_type == "snack":
        return [(item,) for item in ranked[:4]]
    roles = {
        role: [item for item in ranked if item["role"] == role][:6]
        for role in ("whole", "staple", "protein", "vegetable")
    }
    options = [(item,) for item in roles["whole"]]
    slots = (
        ("staple", "protein")
        if meal_type == "breakfast"
        else ("staple", "protein", "vegetable")
    )
    options.extend(product(*(roles[role] for role in slots)))

    def menu_rank(option):
        scores = [rank(item) for item in option]
        overlap = sum(1 for item in option if item["id"] in excluded_ids)
        return (
            overlap,
            sum(score[1] for score in scores) / len(scores),
            sum(score[2] for score in scores),
            tuple(item["id"] for item in option),
        )

    return sorted(options, key=menu_rank)[:4]


def _candidates(db, catalog, attributes, meal_type):
    result = []
    for row in dish_repository.list_candidates(db):
        food_id = row.get("vietfood_food_id")
        food = catalog.get(food_id)
        traits = attributes.get(food_id, {})
        if not food or meal_type not in traits.get("meal_types", []):
            continue
        nutrition = food["nutrition"]
        values = nutrition["values"]
        if any(
            values[key] is None
            for key in ("energy_kcal", "protein_g", "carb_g", "fat_g")
        ):
            continue
        if values["energy_kcal"] <= 0:
            continue
        result.append(
            {
                "id": row["food_id"],
                "vietfood_id": food_id,
                "name": row["name"],
                "nutrition": nutrition,
                "grams": food["reference_serving"]["grams"],
                "tastes": traits.get("tastes", []),
                "role": traits.get("role"),
                "texture": traits.get("texture") or row.get("texture"),
                "allergens": vietfood.allergen_statuses(food_id),
                "source": {
                    "name": row["source_name"],
                    "url": row["source_url"],
                    "recordId": nutrition["record_id"],
                },
            }
        )
    return result


def _portions(profile, option, meal_type, definitions, shared_ids):
    target = (profile.get("energy_target_kcal") or 0) * MEAL_SHARES.get(meal_type, 0)
    energy = sum(
        item["grams"] * item["nutrition"]["values"]["energy_kcal"] / 100
        for item in option
    )
    multiplier = max(0.5, min(2, target / energy)) if target and energy else 1
    items = []
    missing = set()
    for food in option:
        grams = min(10000.0, round(food["grams"] * multiplier, 1))
        known = nutrition_service.catalog_portion(food["nutrition"], definitions, grams)
        missing.update(
            key for key in nutrition_service.CATALOG_KEYS if known[key] is None
        )
        items.append(
            {
                "dishId": food["id"],
                "name": food["name"],
                "grams": grams,
                "nutrition": nutrition_service.display_portion(known),
                "source": food["source"],
                "shared": food["id"] in shared_ids,
            }
        )
    return items, missing


def _llm_choice(meal_type, options, profiles):
    if not options:
        return None, None, "catalog"
    labels = list("ABCD"[: len(options)])
    brief = {}
    for label, option in zip(labels, options):
        names = list(dict.fromkeys(food["name"] for meal in option for food in meal))
        brief[label] = {
            "dishes": names[:8],
            "dinersServed": sum(bool(meal) for meal in option),
            "tasteMatches": sum(
                len(profile["selected_tastes"].intersection(food["tastes"]))
                for profile, meal in zip(profiles, option)
                for food in meal
            ),
        }
    advice_ids = list(
        dict.fromkeys(
            advice_id
            for profile in profiles
            for group in meal_guidance.advice_groups(profile).values()
            for advice_id in group
        )
    )
    context = {
        "meal": meal_type,
        "needs": sorted(
            set().union(*(profile["selected_conditions"] for profile in profiles))
        ),
        "menuOptions": brief,
        "adviceNutrients": {
            advice_id: meal_guidance.advice_item(advice_id)["nutrient"]
            for advice_id in advice_ids
        },
    }
    try:
        picked, advice_id = local_explanation.select_menu(context, labels, advice_ids)
        return options[labels.index(picked)], advice_id, "llm"
    except AppException as exc:
        if exc.code != "LLM_UNAVAILABLE":
            raise
        return options[0], None, "template"


def _member_result(profile, option, meal_type, definitions, shared_ids, llm_advice):
    allergies = profile["selected_allergies"]
    if not option:
        reason = "Danh mục chưa có tổ hợp món cho bữa đã chọn."
        advice = []
        if allergies:
            names = ", ".join(
                ALLERGY_NAMES.get(code, code) for code in sorted(allergies)
            )
            reason = (
                f"Chưa tìm được tổ hợp cho người dị ứng {names}. "
                "Hãy đối chiếu thành phần món."
            )
            advice = [meal_guidance.advice_item("ALLERGY_CROSS_CONTACT")]
        if profile.get("texture_requirements") not in (None, "normal"):
            reason = (
                f"{reason} Kết cấu trong hồ sơ cũng giới hạn lựa chọn."
                if allergies
                else "Chưa có tổ hợp món đáp ứng kết cấu trong hồ sơ."
            )
        return {
            "memberId": profile["member_id"],
            "items": [],
            "totals": None,
            "advice": advice,
            "unavailableReason": reason,
        }
    items, missing = _portions(profile, option, meal_type, definitions, shared_ids)
    totals = nutrition_service.meal_totals(items)
    advice = meal_guidance.priority_advice(profile, totals, missing)
    if allergies:
        advice.append(meal_guidance.advice_item("ALLERGY_CROSS_CONTACT"))
    for ids in meal_guidance.advice_groups(profile).values():
        advice.append(meal_guidance.advice_item(ids[0]))
        if llm_advice in ids[1:]:
            advice.append(meal_guidance.advice_item(llm_advice))
    return {
        "memberId": profile["member_id"],
        "items": items,
        "totals": totals,
        "advice": advice,
    }


def suggest(db, session_id, payload):
    consent_service.require(
        db, session_id, payload.household_id, "store_health_profile"
    )
    profiles = []
    for diner in payload.members:
        profile = member(db, session_id, diner.member_id)
        if profile["household_id"] != payload.household_id:
            raise AppException("NOT_FOUND", "Member not found", 404)
        old_tastes = meal_guidance.codes(profile.get("preferences"))
        profile = dict(profile)
        profile["selected_tastes"] = (
            set(diner.tastes)
            if diner.tastes is not None
            else {TASTE_NAMES[taste] for taste in old_tastes if taste in TASTE_NAMES}
        )
        profile["selected_conditions"] = meal_guidance.conditions(profile)
        try:
            raw_allergies = profile.get("allergies") or []
            if isinstance(raw_allergies, str):
                raw_allergies = json.loads(raw_allergies)
            if not isinstance(raw_allergies, list) or not set(raw_allergies) <= (
                ALLERGY_NAMES.keys() | {"none"}
            ):
                raise ValueError
        except (ValueError, TypeError) as exc:
            raise AppException(
                "PROFILE_ALLERGY_INVALID", "Hãy kiểm tra dị ứng trong hồ sơ.", 422
            ) from exc
        profile["selected_allergies"] = meal_guidance.codes(raw_allergies)
        profiles.append(profile)

    _, kb, foods, _ = vietfood._catalog()
    pool = _candidates(db, foods, kb["attributes"], payload.meal_type)
    household_allergies = set().union(
        *(profile["selected_allergies"] for profile in profiles)
    )
    eligible = [
        [food for food in pool if _allowed(profile, food, household_allergies)]
        for profile in profiles
    ]
    excluded_ids = set(getattr(payload, "exclude_dish_ids", None) or [])
    common_ids = set.intersection(*({food["id"] for food in pool} for pool in eligible))
    common = _options(
        [food for food in pool if food["id"] in common_ids],
        profiles,
        payload.meal_type,
        excluded_ids,
    )
    if common:
        options = [[option] * len(profiles) for option in common]
    else:
        individual = [
            _options(pool, [profile], payload.meal_type, excluded_ids)
            for profile, pool in zip(profiles, eligible)
        ]
        options = [
            [
                selections[min(index, len(selections) - 1)] if selections else ()
                for selections in individual
            ]
            for index in range(max(map(len, individual)))
        ]

    chosen, advice_id, generated_by = _llm_choice(payload.meal_type, options, profiles)
    chosen = chosen or [()] * len(profiles)
    served = [{food["id"] for food in option} for option in chosen if option]
    shared_ids = set.intersection(*served) if len(served) > 1 else set()
    diners = [
        _member_result(
            profile, option, payload.meal_type, kb["nutrients"], shared_ids, advice_id
        )
        for profile, option in zip(profiles, chosen)
    ]
    items = [item for diner in diners for item in diner["items"]]
    return {
        "date": datetime.now(TODAY_ZONE).date().isoformat(),
        "mealType": payload.meal_type,
        "status": (
            "unavailable"
            if not items
            else "partial"
            if not all(chosen)
            else "shared"
            if common
            else "individual"
        ),
        "generatedBy": generated_by,
        "members": diners,
        "totals": nutrition_service.meal_totals(items) if items else None,
    }

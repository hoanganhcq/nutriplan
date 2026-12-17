"""Build valid household options; ask the local model to choose a menu."""

import json
from datetime import datetime, timedelta, timezone
from itertools import product

from app.core.exceptions import AppException
from app.repositories import dish_repository, rule_repository
from app.services import (
    consent_service,
    local_explanation,
    meal_guidance,
    menu_fallback_optimizer,
    nutrition_service,
    vietfood,
)
from app.services.ownership import member

TODAY_ZONE = timezone(timedelta(hours=7))
MEAL_SHARES = {"breakfast": 0.35, "lunch": 0.4, "dinner": 0.25, "snack": 0.1}
MEAL_LABELS = {
    "breakfast": "bữa sáng",
    "lunch": "bữa trưa",
    "dinner": "bữa tối",
    "snack": "bữa phụ",
}
TASTE_LABELS = {
    "sour": "Chua",
    "spicy": "Cay",
    "sweet": "Ngọt",
    "salty": "Mặn",
    "bitter": "Đắng",
}
CONDITION_LABELS = {
    "hypertension": "Tăng huyết áp",
    "diabetes": "Đái tháo đường",
    "kidney_disease": "Bệnh thận mạn",
    "cardiovascular_disease": "Bệnh tim mạch",
}
TEXTURE_LABELS = {"soft": "mềm, dễ nhai", "liquid": "lỏng"}
SODIUM_CONDITIONS = {"hypertension", "cardiovascular_disease", "kidney_disease"}
# One matched taste weighs about as much as a clear nutrient difference, so
# the taste checkboxes change the menu without overriding clinical ranking.
TASTE_WEIGHT = 0.35
MUTED_TASTE_WEIGHT = 0.1
CURED_OR_PICKLED = (
    "nem chua",
    "chả quế",
    "giò lụa",
    "giò bò",
    "giò thủ",
    "chả lợn",
    "lạp xường",
    "xúc xích",
    "dưa cải",
    "cà pháo",
    "kiệu",
    "nhút",
    "mắm",
)
LOW_DENSITY_KCAL = 60
SOUP_CAP_G = 450.0
BOWL_CAP_G = 650.0
SOUPY = ("canh", "lẩu", "súp", "cháo")
OFFAL = (
    "óc ",
    "bầu dục",
    "gan ",
    "lòng ",
    "dạ dày",
    "mề ",
    "tim ",
    "tai lợn",
    "lưỡi ",
)
# Plausible kcal band of one meal when the profile has no daily kcal goal.
REFERENCE_BANDS = {
    "breakfast": (300, 700),
    "lunch": (450, 900),
    "dinner": (350, 750),
    "snack": (80, 300),
}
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
        if conditions & SODIUM_CONDITIONS and any(
            k in name_l for k in CURED_OR_PICKLED
        ):
            health -= 0.5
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
    if not conditions:
        if values["fiber_g"] is not None:
            health += min(values["fiber_g"] * portions, 5) / 25
        if any(k in name_l for k in ("chiên", "rán", "coca", "bọc đường")):
            health -= 0.15
    return health, taste


def _taste_weights(profile):
    """Weight each selected taste; soften tastes that work against a condition."""
    weights = dict.fromkeys(profile.get("selected_tastes") or (), TASTE_WEIGHT)
    for taste in _muted_tastes(profile):
        weights[taste] = MUTED_TASTE_WEIGHT
    return weights


def _muted_tastes(profile):
    if (profile.get("age") or 0) < 18:
        return set()
    conditions = profile.get("selected_conditions") or set()
    selected = profile.get("selected_tastes") or set()
    muted = set()
    if "salty" in selected and conditions & SODIUM_CONDITIONS:
        muted.add("salty")
    if "sweet" in selected and "diabetes" in conditions:
        muted.add("sweet")
    return muted


def _utility(profile, candidate, meal_type):
    health, _ = _food_score(profile, candidate)
    weights = _taste_weights(profile)
    taste = sum(weights.get(code, 0) for code in candidate.get("tastes") or ())
    culinary = 0.0
    name_l = (candidate.get("name") or "").lower()
    if (
        meal_type in {"lunch", "dinner"}
        and candidate.get("role") == "staple"
        and name_l.startswith("cơm")
    ):
        culinary += 0.15
    if any(k in name_l for k in OFFAL):
        # Offal is not everyday fare; CKD adds a phosphorus/purine concern.
        culinary -= 0.35
        if (profile.get("age") or 0) >= 18 and "kidney_disease" in (
            profile.get("selected_conditions") or set()
        ):
            culinary -= 0.45
    return health + taste + culinary


def _meal_target(profile, meal_type):
    try:
        daily = float(profile.get("energy_target_kcal") or 0)
    except (TypeError, ValueError):
        return None
    return round(daily * MEAL_SHARES.get(meal_type, 0), 1) if daily > 0 else None


def _is_soupy(food):
    return any(word in (food.get("name") or "").lower() for word in SOUPY)


def _scaled_grams(option, target):
    """Scale portions toward the meal kcal target within realistic bounds.

    Soups and low-density vegetables (< 60 kcal/100 g or soupy dishes) are
    capped strictly at SOUP_CAP_G (450 g). Other dishes share one ratio,
    bounded per dish: staples 0.5-2x, proteins 0.5-1.6x, bowls (reference
    >= 250 g) 0.6-1.3x and at most BOWL_CAP_G (650 g).
    """
    base = [
        min(float(food["grams"]), SOUP_CAP_G)
        if _is_soupy(food)
        else float(food["grams"])
        for food in option
    ]
    density = [food["nutrition"]["values"]["energy_kcal"] / 100 for food in option]
    energy = sum(grams * kcal for grams, kcal in zip(base, density))
    if not target or energy <= 0:
        return [round(g, 1) for g in base]
    low = [
        (_is_soupy(food) or kcal * 100 < LOW_DENSITY_KCAL) and len(option) > 1
        for food, kcal in zip(option, density)
    ]
    low_ratio = max(1.0, min(1.5, target / energy))
    fixed = [
        min(grams * low_ratio, SOUP_CAP_G) if is_low else None
        for grams, is_low in zip(base, low)
    ]
    remaining = target - sum(
        grams * kcal for grams, kcal in zip(fixed, density) if grams is not None
    )
    bounds = []
    for food, grams in zip(option, base):
        if _is_soupy(food):
            bounds.append((0.6, min(1.3, SOUP_CAP_G / max(grams, 1.0))))
        elif food.get("role") == "whole" or grams >= 250:
            bounds.append((0.6, min(1.3, max(0.6, BOWL_CAP_G / max(grams, 1.0)))))
        elif food.get("role") == "protein":
            bounds.append((0.5, 1.6))
        else:
            bounds.append((0.5, 2.0))

    def scaled(ratio):
        return [
            done if done is not None else grams * max(lo, min(hi, ratio))
            for grams, done, (lo, hi) in zip(base, fixed, bounds)
        ]

    def free_energy(ratio):
        return sum(
            grams * kcal
            for grams, kcal, done in zip(scaled(ratio), density, fixed)
            if done is None
        )

    lower, upper = 0.3, 3.0
    for _ in range(40):
        middle = (lower + upper) / 2
        if free_energy(middle) < remaining:
            lower = middle
        else:
            upper = middle
    return [round(min(10000.0, grams), 1) for grams in scaled(lower)]


_CONDITION_RULE_CODES = {
    "hypertension": {"htn", "hypertension"},
    "diabetes": {"t2d", "t2dm", "diabetes"},
    "kidney_disease": {"ckd", "kidney_disease"},
    "cardiovascular_disease": {"cvd", "cardiovascular_disease"},
}
_RULE_TO_CATALOG_KEY = {
    "energyKcal": "energy_kcal",
    "energy_kcal": "energy_kcal",
    "kcal": "energy_kcal",
    "proteinG": "protein_g",
    "protein_g": "protein_g",
    "carbG": "carb_g",
    "carb_g": "carb_g",
    "fatG": "fat_g",
    "fat_g": "fat_g",
    "satFatG": "sat_fat_g",
    "sat_fat_g": "sat_fat_g",
    "sugarG": "sugar_g",
    "sugar_g": "sugar_g",
    "addedSugarG": "added_sugar_g",
    "added_sugar_g": "added_sugar_g",
    "sodiumMg": "sodium_mg",
    "sodium_mg": "sodium_mg",
    "potassiumMg": "potassium_mg",
    "potassium_mg": "potassium_mg",
    "phosphorusMg": "phosphorus_mg",
    "phosphorus_mg": "phosphorus_mg",
}


def _meal_upper_limits(profile, enabled_rules):
    if not enabled_rules or (profile.get("age") or 0) < 18:
        return []
    codes = {"general"}
    for cond in profile.get("selected_conditions") or ():
        codes |= _CONDITION_RULE_CODES.get(cond, {cond.casefold()})
    limits = []
    for rule in enabled_rules:
        if rule.get("scope") != "meal":
            continue
        if rule.get("operator") not in {"lt", "lte"}:
            continue
        if (rule.get("condition_name") or "").casefold() not in codes:
            continue
        key = _RULE_TO_CATALOG_KEY.get(rule.get("nutrient"))
        if key:
            limits.append((key, rule["operator"], float(rule["threshold"])))
    return limits


def _rule_exceeded(op, total, limit):
    return total >= limit if op == "lt" else total > limit


def _scaled_grams_for_profile(profile, option, target, enabled_rules=()):
    grams = _scaled_grams(option, target)
    limits = _meal_upper_limits(profile, enabled_rules)
    if not limits:
        return grams
    base = [
        min(float(food["grams"]), SOUP_CAP_G)
        if _is_soupy(food)
        else float(food["grams"])
        for food in option
    ]
    adjusted = list(grams)
    for _ in range(3):
        changed = False
        for key, op, threshold in limits:
            contribs = [
                (food["nutrition"]["values"].get(key) or 0.0) * g / 100.0
                for food, g in zip(option, adjusted)
            ]
            total = sum(contribs)
            if not _rule_exceeded(op, total, threshold) or total <= 0:
                continue
            target_total = threshold * (0.95 if op == "lt" else 0.97)
            ratio = target_total / total
            for idx, contrib in enumerate(contribs):
                if contrib > 0:
                    min_g = max(25.0, base[idx] * 0.45)
                    new_g = round(max(min_g, adjusted[idx] * ratio), 1)
                    if new_g < adjusted[idx]:
                        adjusted[idx] = new_g
                        changed = True
        if not changed:
            break
    return adjusted


def _meal_rule_violations(profile, option, target, enabled_rules=()):
    limits = _meal_upper_limits(profile, enabled_rules)
    if not limits:
        return 0
    grams = _scaled_grams_for_profile(profile, option, target, enabled_rules)
    count = 0
    for key, op, threshold in limits:
        vals = [food["nutrition"]["values"].get(key) for food in option]
        if any(v is None for v in vals):
            continue
        total = sum(v * g / 100.0 for v, g in zip(vals, grams))
        if _rule_exceeded(op, total, threshold):
            count += 1
    return count


def _option_kcal(option, grams):
    return sum(
        weight * food["nutrition"]["values"]["energy_kcal"] / 100
        for food, weight in zip(option, grams)
    )


def _options(pool, profiles, meal_type, excluded_ids=frozenset(), enabled_rules=()):
    meal_salt = {"breakfast": 0, "lunch": 1, "dinner": 2, "snack": 3}.get(meal_type, 0)
    day_seed = datetime.now(TODAY_ZONE).date().toordinal()
    targets = [_meal_target(profile, meal_type) for profile in profiles]
    utility = {
        candidate["id"]: sum(
            _utility(profile, candidate, meal_type) for profile in profiles
        )
        for candidate in pool
    }

    def rank(candidate):
        return (
            candidate["id"] in excluded_ids,
            round(-utility[candidate["id"]], 4),
            (candidate["id"] * 37 + meal_salt * 13) % 97,
            candidate["id"],
        )

    ranked = sorted(pool, key=rank)
    if meal_type == "snack":
        options = [(item,) for item in ranked[:10]]
    else:
        limits = {"whole": 6, "staple": 5, "protein": 7, "vegetable": 7}
        roles = {
            role: [item for item in ranked if item["role"] == role][:limit]
            for role, limit in limits.items()
        }
        options = [(item,) for item in roles["whole"]]
        slots = (
            ("staple", "protein")
            if meal_type == "breakfast"
            else ("staple", "protein", "vegetable")
        )
        options.extend(product(*(roles[role] for role in slots)))

    def kcal_penalty(option):
        penalty = 0.0
        for profile, target in zip(profiles, targets):
            if target:
                grams = _scaled_grams_for_profile(
                    profile, option, target, enabled_rules
                )
                reached = _option_kcal(option, grams)
                penalty += max(0.0, abs(reached - target) / target - 0.1) * 1.5
            else:
                low, high = REFERENCE_BANDS.get(meal_type, (0, 10000))
                reached = _option_kcal(option, [item["grams"] for item in option])
                outside = max(low - reached, reached - high, 0.0)
                penalty += outside / high * 1.5
            penalty += 25.0 * _meal_rule_violations(
                profile, option, target, enabled_rules
            )
        soupy = sum(
            1 for item in option if any(word in item["name"].lower() for word in SOUPY)
        )
        return penalty + 0.5 * max(0, soupy - 1)

    def base_key(option):
        ids = [item["id"] for item in option]
        overlap = sum(1 for dish_id in ids if dish_id in excluded_ids)
        prefer_multi = int(meal_type in {"lunch", "dinner"} and len(option) == 1)
        mean = sum(utility[dish_id] for dish_id in ids) / len(ids)
        # Small day/meal rotation among near-equal menus keeps "today" fresh.
        rotation = ((sum(ids) * 31 + day_seed * 17 + meal_salt * 7) % 89) / 89
        score = -mean + kcal_penalty(option) + rotation * 0.06
        return overlap, prefer_multi, score, tuple(ids)

    shortlist = sorted((base_key(option), option) for option in options)[:40]
    picked = []
    while shortlist and len(picked) < 4:
        seen = {item["id"] for option in picked for item in option}

        def diverse(entry):
            key, option = entry
            repeats = sum(1 for item in option if item["id"] in seen)
            return key[0], key[1], key[2] + 0.3 * repeats, key[3]

        best = min(shortlist, key=diverse)
        shortlist.remove(best)
        picked.append(best[1])
    return picked


def _candidates(db, catalog, attributes, meal_type):
    result = []
    for row in dish_repository.list_candidates(db):
        food_id = row.get("vietfood_food_id")
        food = catalog.get(food_id)
        traits = attributes.get(food_id, {})
        if not food or meal_type not in traits.get("meal_types", []):
            continue
        nutrition = food["nutrition"]
        values = nutrition_service.resolved_values(food_id, nutrition["values"])
        if values["energy_kcal"] <= 0:
            continue
        resolved_nutrition = {**nutrition, "values": values}
        result.append(
            {
                "id": row["food_id"],
                "vietfood_id": food_id,
                "name": row["name"],
                "nutrition": resolved_nutrition,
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


def _portions(profile, option, meal_type, definitions, shared_ids, enabled_rules=()):
    target = _meal_target(profile, meal_type)
    selected = profile.get("selected_tastes") or set()
    items = []
    missing = set()
    for food, grams in zip(
        option, _scaled_grams_for_profile(profile, option, target, enabled_rules)
    ):
        display = nutrition_service.resolved_catalog_portion(
            food.get("vietfood_id"), food["nutrition"], definitions, grams
        )
        items.append(
            {
                "dishId": food["id"],
                "name": food["name"],
                "grams": grams,
                "nutrition": display,
                "source": food["source"],
                "shared": food["id"] in shared_ids,
                "matchedTastes": sorted(selected.intersection(food["tastes"])),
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


def _number(value):
    return f"{value:,.0f}".replace(",", ".")


def _nutrient(totals, missing, key, label, unit):
    if key in missing:
        return f"{label} chưa đủ số liệu"
    return f"{label} ~{_number(totals.get(key) or 0)} {unit}"


def _reasons(profile, option, totals, missing, meal_type, target):
    """Short, number-backed reasons: kcal, taste, conditions, allergy."""
    label = MEAL_LABELS.get(meal_type, "bữa ăn")
    kcal = totals.get("kcal") or 0
    if target:
        daily = float(profile["energy_target_kcal"])
        origin = (
            "nhập cho hôm nay" if profile.get("energy_goal_override") else "theo hồ sơ"
        )
        share = round(MEAL_SHARES.get(meal_type, 0) * 100)
        reasons = [
            f"Năng lượng: mục tiêu {label} ~{_number(target)} kcal "
            f"({share}% của {_number(daily)} kcal/ngày, {origin}); "
            f"khẩu phần gợi ý đạt {_number(kcal)} kcal "
            f"(~{round(kcal / target * 100)}%)."
        ]
    else:
        reasons = [
            f"Năng lượng: chưa có mục tiêu kcal/ngày nên dùng khẩu phần "
            f"tham chiếu (~{_number(kcal)} kcal). Nhập mục tiêu để chia "
            "khẩu phần sát hơn."
        ]

    selected = profile.get("selected_tastes") or set()
    if selected:
        parts = []
        hits = []
        misses = []
        for code in sorted(selected):
            names = [food["name"] for food in option if code in food["tastes"]]
            if names:
                hits.append(f"{TASTE_LABELS[code]} ({', '.join(names[:2])})")
            else:
                misses.append(TASTE_LABELS[code])
        if hits:
            parts.append("hợp vị " + "; ".join(hits))
        if misses:
            parts.append(
                "chưa có món vị "
                + ", ".join(misses)
                + " phù hợp hồ sơ trong danh mục cho bữa này"
            )
        muted = _muted_tastes(profile)
        if muted:
            parts.append(
                "giảm ưu tiên vị "
                + ", ".join(TASTE_LABELS[code] for code in sorted(muted))
                + " vì bệnh lý"
            )
        reasons.append("Khẩu vị: " + "; ".join(parts) + ".")

    conditions = profile.get("selected_conditions") or set()
    adult = (profile.get("age") or 0) >= 18
    if adult and conditions & SODIUM_CONDITIONS:
        names = ", ".join(
            CONDITION_LABELS[code] for code in sorted(conditions & SODIUM_CONDITIONS)
        )
        sodium = _nutrient(totals, missing, "sodiumMg", "natri cả bữa", "mg")
        reasons.append(
            f"{names}: {sodium} (cả ngày nên < 2.000 mg); đã ưu tiên món ít "
            "natri, hạ ưu tiên đồ muối, giò chả. Nêm nhạt, chấm ít nước mắm."
        )
    if adult and "diabetes" in conditions:
        carb = _nutrient(totals, missing, "carbG", "carb", "g")
        fiber = _nutrient(totals, missing, "fiberG", "chất xơ", "g")
        added = _nutrient(totals, missing, "addedSugarG", "đường bổ sung", "g")
        reasons.append(
            f"Đái tháo đường: {carb}, {fiber}, {added}; đã ưu tiên món ít "
            "đường, nhiều xơ. Ăn rau và đạm trước, tinh bột sau."
        )
    if adult and "cardiovascular_disease" in conditions:
        sat = _nutrient(totals, missing, "satFatG", "chất béo bão hòa", "g")
        reasons.append(
            f"Bệnh tim mạch: {sat}; đã hạ ưu tiên món chiên rán và nội tạng."
        )
    if adult and "kidney_disease" in conditions:
        protein = _nutrient(totals, missing, "proteinG", "đạm", "g")
        potassium = _nutrient(totals, missing, "potassiumMg", "kali", "mg")
        phosphorus = _nutrient(totals, missing, "phosphorusMg", "phospho", "mg")
        reasons.append(
            f"Bệnh thận mạn: {protein}, {potassium}, {phosphorus}; lượng đạm "
            "và kali cần theo chỉ định của bác sĩ điều trị."
        )

    allergies = profile.get("selected_allergies") or set()
    if allergies:
        names = ", ".join(ALLERGY_NAMES.get(code, code) for code in sorted(allergies))
        reasons.append(
            f"Dị ứng: chỉ giữ món có công thức ghi nhận không chứa {names}; "
            "vẫn hỏi kỹ nguyên liệu và tránh dùng chung dụng cụ."
        )
    texture = profile.get("texture_requirements")
    if texture in TEXTURE_LABELS:
        reasons.append(f"Kết cấu: chỉ chọn món {TEXTURE_LABELS[texture]}.")
    if not (adult and conditions) and not allergies:
        reasons.append(
            "Sức khỏe: hồ sơ chưa ghi bệnh lý hay dị ứng; ưu tiên món nhiều "
            "chất xơ, ít chiên rán."
        )
    return reasons


def _member_result(
    profile, option, meal_type, definitions, shared_ids, llm_advice, enabled_rules=()
):
    allergies = profile["selected_allergies"]
    target = _meal_target(profile, meal_type)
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
            "targetKcal": target,
            "reasons": [],
        }
    items, missing = _portions(
        profile, option, meal_type, definitions, shared_ids, enabled_rules
    )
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
        "targetKcal": target,
        "reasons": _reasons(profile, option, totals, missing, meal_type, target),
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
        override = getattr(diner, "energy_goal_kcal", None)
        if override:
            profile["energy_target_kcal"] = override
            profile["energy_goal_override"] = True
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
    enabled_rules = rule_repository.enabled_rules(db)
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
        enabled_rules,
    )
    if common:
        options = [[option] * len(profiles) for option in common]
    else:
        individual = []
        for profile, eligible_pool in zip(profiles, eligible):
            strict_opts = _options(
                eligible_pool, [profile], payload.meal_type, excluded_ids, enabled_rules
            )
            if strict_opts:
                individual.append(strict_opts)
            elif profile.get("texture_requirements") != "other" and pool:
                cond_codes = {"general"}
                for cond in profile.get("selected_conditions") or ():
                    cond_codes |= _CONDITION_RULE_CODES.get(cond, {cond.casefold()})
                applicable_rules = [
                    rule
                    for rule in enabled_rules
                    if (rule.get("condition_name") or "").casefold() in cond_codes
                ]
                fb = menu_fallback_optimizer.optimize_fallback_single_meal(
                    profile,
                    payload.meal_type,
                    pool,
                    _meal_target(profile, payload.meal_type),
                    applicable_rules,
                    profile.get("selected_allergies") or set(),
                    excluded_ids,
                )
                individual.append([fb] if fb else [])
            else:
                individual.append([])
        max_len = max(map(len, individual), default=0)
        options = [
            [
                selections[min(index, len(selections) - 1)] if selections else ()
                for selections in individual
            ]
            for index in range(max_len)
        ]

    chosen, advice_id, generated_by = _llm_choice(payload.meal_type, options, profiles)
    chosen = chosen or [()] * len(profiles)
    served = [{food["id"] for food in option} for option in chosen if option]
    shared_ids = set.intersection(*served) if len(served) > 1 else set()
    diners = [
        _member_result(
            profile,
            option,
            payload.meal_type,
            kb["nutrients"],
            shared_ids,
            advice_id,
            enabled_rules,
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

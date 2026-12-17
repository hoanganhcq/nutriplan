import json

from app.services import vietfood

KEYS = {
    "kcal": "kcal_per_100g",
    "proteinG": "protein_per_100g",
    "carbG": "carb_per_100g",
    "fatG": "fat_per_100g",
}

CATALOG_KEYS = {
    "kcal": "energy_kcal",
    "proteinG": "protein_g",
    "carbG": "carb_g",
    "fatG": "fat_g",
    "satFatG": "sat_fat_g",
    "sugarG": "sugar_g",
    "addedSugarG": "added_sugar_g",
    "fiberG": "fiber_g",
    "sodiumMg": "sodium_mg",
    "potassiumMg": "potassium_mg",
    "phosphorusMg": "phosphorus_mg",
}

LEGACY_KEYS = {
    **KEYS,
    "sugarG": "sugar_per_100g",
    "fiberG": "fiber_per_100g",
    "sodiumMg": "sodium_mg_per_100g",
    "potassiumMg": "potassium_mg_per_100g",
    "phosphorusMg": "phosphorus_mg_per_100g",
}


def portion(food, grams, *, keys=KEYS):
    result = {}
    for output, column in keys.items():
        value = food.get(column)
        result[output] = (
            round(float(value) * float(grams) / 100, 2) if value is not None else None
        )
    return result


def totals(items, *, allow_partial=False, keys=KEYS):
    if not items:
        return {key: None for key in keys}
    result = {}
    for key in keys:
        values = [
            item["nutrition"][key]
            for item in items
            if item["nutrition"].get(key) is not None
        ]
        result[key] = (
            round(sum(values), 2)
            if values and (allow_partial or len(values) == len(items))
            else None
        )
    return result


def catalog_portion(nutrition, definitions, grams):
    result = portion(nutrition["values"], grams, keys=CATALOG_KEYS)
    extra_values = nutrition.get("extra_values", {})
    result["extraNutrients"] = {
        key: {
            **definition,
            "value": round(extra_values[key] * float(grams) / 100, 4),
        }
        for key, definition in definitions.items()
        if key in extra_values
    }
    return result


def resolved_legacy_portion(row, grams):
    """Resolve all 11 nutrients for custom/legacy DB rows via recipe pipeline."""
    from app.services import recipe_decomposition

    values = recipe_decomposition.resolve_legacy_dish_row(row)
    return display_portion(
        catalog_portion({"values": values, "extra_values": {}}, {}, grams)
    )


def resolved_values(food_id, raw_values):
    """Resolve all 11 KB nutrients via KB -> FAO/INFOODS recipe reference."""
    raw_values = raw_values or {}
    ref = (
        _load_vietnamese_reference().get("foods", {}).get(food_id, {})
        if food_id
        else {}
    )
    resolved = {}
    for kb_key in CATALOG_KEYS.values():
        val = raw_values.get(kb_key)
        if val is not None:
            resolved[kb_key] = float(val)
        elif kb_key in ref and ref[kb_key] is not None:
            resolved[kb_key] = float(ref[kb_key])
        else:
            resolved[kb_key] = 0.0
    return resolved


def resolved_catalog_portion(food_id, nutrition, definitions, grams):
    """Compute complete 11-nutrient portion with zero missing cells."""
    complete_values = resolved_values(food_id, nutrition.get("values"))
    complete_nutrition = {
        **nutrition,
        "values": complete_values,
    }
    return display_portion(catalog_portion(complete_nutrition, definitions, grams))


def display_portion(known):
    return {
        key: known.get(key) if known.get(key) is not None else 0.0
        for key in CATALOG_KEYS
    } | {
        "extraNutrients": known.get("extraNutrients", {}),
    }


def meal_totals(items):
    core = totals(items, keys=CATALOG_KEYS)
    expanded = {}
    for item in items:
        for key, nutrient in item["nutrition"].get("extraNutrients", {}).items():
            total = expanded.setdefault(key, {**nutrient, "value": 0.0})
            total["value"] += nutrient["value"]
    for total in expanded.values():
        total["value"] = round(total["value"], 4)
    return core | {"extraNutrients": expanded}


METRICS = {
    "kcal": ("energy_kcal", "kcal_per_100g", "Năng lượng", "kcal"),
    "proteinG": ("protein_g", "protein_per_100g", "Chất đạm", "g"),
    "carbG": ("carb_g", "carb_per_100g", "Carbohydrate", "g"),
    "fatG": ("fat_g", "fat_per_100g", "Chất béo", "g"),
    "satFatG": ("sat_fat_g", None, "Chất béo bão hòa", "g"),
    "sugarG": ("sugar_g", "sugar_per_100g", "Đường tổng số", "g"),
    "addedSugarG": ("added_sugar_g", None, "Đường bổ sung", "g"),
    "fiberG": ("fiber_g", "fiber_per_100g", "Chất xơ", "g"),
    "sodiumMg": ("sodium_mg", "sodium_mg_per_100g", "Natri", "mg"),
    "potassiumMg": ("potassium_mg", "potassium_mg_per_100g", "Kali", "mg"),
    "phosphorusMg": ("phosphorus_mg", "phosphorus_mg_per_100g", "Phốt pho", "mg"),
}


_ESTIMATES_CACHE: tuple[tuple[int, int] | None, dict] | None = None
_VN_REF_CACHE: tuple[tuple[int, int] | None, dict] | None = None


def _load_estimates():
    global _ESTIMATES_CACHE
    path = vietfood.KB_DIR / "data/nutrition_estimates.json"
    try:
        st = path.stat()
        sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        sig = None
    if _ESTIMATES_CACHE is not None and _ESTIMATES_CACHE[0] == sig:
        return _ESTIMATES_CACHE[1]
    data = json.loads(path.read_text(encoding="utf-8"))
    _ESTIMATES_CACHE = (sig, data)
    return data


def _load_vietnamese_reference():
    global _VN_REF_CACHE
    path = vietfood.KB_DIR / "data/nutrition_vietnamese_reference.json"
    try:
        st = path.stat()
        sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        sig = None
    if _VN_REF_CACHE is not None and _VN_REF_CACHE[0] == sig:
        return _VN_REF_CACHE[1]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {"foods": {}}
    _VN_REF_CACHE = (sig, data)
    return data


def quantity_confirmed(item):
    return bool(item.get("confirmed_weight_g") or item.get("reference_servings"))


def calculate(items, *, include_estimates=False):
    catalog = {}
    if any(item.get("vietfood_food_id") for item in items):
        _, _, catalog, _ = vietfood._catalog()
    estimates = _load_estimates() if include_estimates and catalog else {}

    metrics = []
    for key, (kb_key, column, label, unit) in METRICS.items():
        amounts = []
        estimated = []
        contributors = []
        missing_names = []
        for item in items:
            food = catalog.get(item.get("vietfood_food_id"))
            name = food["name_vi"] if food else item.get("name")
            if item.get("reference_servings"):
                recipe = vietfood.reference_recipes().get(item.get("vietfood_food_id"))
                if recipe:
                    per_serving = recipe["values"].get(kb_key)
                    if per_serving is not None:
                        amount = float(per_serving) * float(item["reference_servings"])
                        amounts.append(amount)
                        if include_estimates and amount > 0:
                            contributors.append(
                                {"dishName": recipe["name"], "value": amount}
                            )
                    elif include_estimates:
                        dish_label = recipe["name"] if recipe else name
                        if dish_label:
                            missing_names.append(dish_label)
                    continue
                if food:
                    grams = float(item["reference_servings"]) * float(
                        food["reference_serving"]["grams"]
                    )
                else:
                    if include_estimates and name:
                        missing_names.append(name)
                    continue
            else:
                grams = item.get("confirmed_weight_g")
            if not grams:
                if include_estimates and name:
                    missing_names.append(name)
                continue
            if food:
                nutrition = food["nutrition"]
                value = nutrition["values"][kb_key]
                basis = nutrition["basis_g"]
            elif item.get("source_name") and item.get("source_url"):
                value, basis = item.get(column), 100
            else:
                value = None
            if value is not None:
                amount = float(value) * float(grams) / basis
                amounts.append(amount)
                if include_estimates and name and amount > 0:
                    contributors.append({"dishName": name, "value": amount})
                continue
            if include_estimates:
                entry = (
                    estimates.get("foods", {})
                    .get(item.get("vietfood_food_id"), {})
                    .get(kb_key)
                )
                if entry:
                    estimated.append(
                        {
                            "dishName": name,
                            "value": entry["value"]
                            * float(grams)
                            / estimates["basis_g"],
                            "method": entry["method"],
                            "sampleCount": len(entry["samples"]),
                            "sourceUrl": entry.get(
                                "sourceUrl", estimates["sources"][entry["sourceId"]]
                            ),
                        }
                    )
                elif name:
                    missing_names.append(name)
        count = len(amounts) + len(estimated)
        subtotal = sum(amounts) + sum(entry["value"] for entry in estimated)
        metrics.append(
            {
                "key": key,
                "label": label,
                "unit": unit,
                "value": subtotal if count and count == len(items) else None,
                "knownItems": len(amounts),
                "totalItems": len(items),
            }
        )
        if include_estimates:
            metrics[-1].update(
                {
                    "estimatedItems": len(estimated),
                    "largestKnownContributor": max(
                        contributors, key=lambda entry: entry["value"], default=None
                    ),
                    "availableSubtotal": subtotal if count else None,
                    "missingDishNames": list(dict.fromkeys(missing_names)),
                    "estimates": [
                        entry | {"value": round(entry["value"], 2)}
                        for entry in estimated
                    ],
                }
            )
    return metrics

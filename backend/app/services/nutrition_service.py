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
    result["extraNutrients"] = {
        key: {
            **definition,
            "value": round(
                nutrition.get("extra_values", {}).get(key, 0.0) * float(grams) / 100, 4
            ),
        }
        for key, definition in definitions.items()
    }
    return result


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

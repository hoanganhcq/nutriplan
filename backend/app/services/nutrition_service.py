import json
from functools import lru_cache

from app.services import vietfood

KEYS = {
    "kcal": "kcal_per_100g",
    "proteinG": "protein_per_100g",
    "carbG": "carb_per_100g",
    "fatG": "fat_per_100g",
}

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


@lru_cache(maxsize=1)
def _load_estimates():
    path = vietfood.KB_DIR / "data/nutrition_estimates.json"
    return json.loads(path.read_text(encoding="utf-8"))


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
                if include_estimates:
                    recipe = vietfood.reference_recipes()[item["vietfood_food_id"]]
                    per_serving = recipe["values"].get(kb_key)
                    if per_serving is None:
                        missing_names.append(recipe["name"])
                    else:
                        estimated.append(
                            {
                                "dishName": recipe["name"],
                                "value": per_serving
                                * float(item["reference_servings"]),
                                "method": "reference_recipe",
                                "sampleCount": 1,
                                "sourceUrl": recipe["sourceUrl"],
                            }
                        )
                continue
            if not item.get("confirmed_weight_g"):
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
                amount = float(value) * float(item["confirmed_weight_g"]) / basis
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
                            * float(item["confirmed_weight_g"])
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


def portion(food, grams):
    if food.get("reference_servings"):
        values = vietfood.reference_recipes()[food["vietfood_food_id"]]["values"]
        return {
            key: round(values[nutrient] * float(food["reference_servings"]), 2)
            if nutrient in values
            else None
            for key, (nutrient, _, _, _) in METRICS.items()
            if key in KEYS
        }
    result = {}
    for output, column in KEYS.items():
        value = food.get(column)
        result[output] = (
            round(float(value) * float(grams) / 100, 2) if value is not None else None
        )
    return result


def totals(items):
    if not items:
        return {key: None for key in KEYS}
    result = {}
    for key in KEYS:
        values = [item["nutrition"][key] for item in items]
        result[key] = (
            round(sum(values), 2)
            if all(value is not None for value in values)
            else None
        )
    return result

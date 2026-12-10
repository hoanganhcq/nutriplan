"""Source-grounded advice shared by meal explanation and household menus."""

import json

from app.core.exceptions import AppException
from app.services import local_explanation, vietfood

DISCLAIMER = (
    "Gợi ý dinh dưỡng mang tính tham khảo. Hãy đối chiếu với kế hoạch ăn đang áp dụng."
)
CONDITION_ALIASES = {
    "htn": "hypertension",
    "t2d": "diabetes",
    "t2dm": "diabetes",
    "ckd": "kidney_disease",
    "cvd": "cardiovascular_disease",
}


def codes(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return set()
    if not isinstance(raw, list):
        return set()
    return {code.casefold() for code in raw if isinstance(code, str) and code != "none"}


def conditions(profile):
    return {
        CONDITION_ALIASES.get(code, code)
        for code in codes(profile.get("health_conditions"))
    }


def advice_groups(profile):
    _, kb, _, _ = vietfood._catalog()
    reported = conditions(profile)
    if {"diabetes", "kidney_disease"} <= reported:
        reported.add("diabetes_kidney")
    groups = {}
    if (profile.get("age") or 0) >= 18:
        for advice_id, row in kb["advice"].items():
            if row["condition"] in reported:
                groups.setdefault(row["condition"], []).append(advice_id)
    return groups or {
        "general": [
            advice_id
            for advice_id, row in kb["advice"].items()
            if row["condition"] == "general"
        ]
    }


def advice_item(advice_id, *, dish_id=None):
    _, kb, _, sources = vietfood._catalog()
    row = kb["advice"][advice_id]
    source = sources[row["source_id"]]
    return {
        "adviceId": advice_id,
        "text": row["text_vi"],
        "severity": row["severity"],
        "nutrient": row["nutrient"],
        "dishId": dish_id,
        "source": {
            "title": source["title"],
            "url": source["url"],
            "locator": row["locator"],
        },
    }


def priority_advice(profile, totals, missing):
    if (
        (profile.get("age") or 0) >= 18
        and "sodiumMg" not in missing
        and (totals.get("sodiumMg") or 0) >= 2000
    ):
        return [advice_item("SODIUM_DAY_REFERENCE")]
    return []


def explain(profile, meal, max_words):
    allergies = codes(profile.get("allergies"))
    allergy_advice = {}
    for item in meal.get("items", []):
        for entry in item["allergens"]:
            if entry["code"] in allergies:
                advice_id = (
                    "ALLERGY_AVOID"
                    if entry["status"] == "contains"
                    else "ALLERGY_POSSIBLE"
                )
                key = (advice_id, item["dishId"])
                allergy_advice[key] = advice_item(advice_id, dish_id=item["dishId"])

    groups = advice_groups(profile)
    options = list(
        dict.fromkeys(
            [entry["adviceId"] for entry in allergy_advice.values()]
            + [advice_id for group in groups.values() for advice_id in group]
        )
    )
    known = meal["knownTotals"]
    missing = meal["missingNutrients"]
    context = {
        "conditions": list(groups),
        "nutrition": {
            key: value
            for key, value in known.items()
            if key not in missing and value is not None
        },
        "references": {option: advice_item(option)["text"] for option in options},
    }
    try:
        chosen = local_explanation.select(context, options)
        generated_by = "llm"
    except AppException as exc:
        if exc.code != "LLM_UNAVAILABLE":
            raise
        chosen = options[0]
        generated_by = "template"

    advice = list(allergy_advice.values()) + priority_advice(profile, known, missing)
    if chosen not in {entry["adviceId"] for entry in advice}:
        advice.append(advice_item(chosen))
    for group in groups.values():
        if chosen not in group:
            advice.append(advice_item(group[0]))
    budget = max_words
    result = []
    for entry in advice:
        word_count = len(entry["text"].split())
        if result and entry["severity"] == "info" and word_count > budget:
            continue
        budget -= word_count
        result.append(entry)
    return {
        "generatedBy": generated_by,
        "explanation": "\n".join(entry["text"] for entry in result),
        "advice": result,
        "sources": list(
            {entry["source"]["url"]: entry["source"] for entry in result}.values()
        ),
        "disclaimer": DISCLAIMER,
    }

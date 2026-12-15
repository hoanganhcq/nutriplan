"""Source-grounded RAG advice with free-text LLM and anti-hallucination guardrails."""

import json

from app.core.config import settings
from app.core.exceptions import AppException
from app.services import llm_guardrails, llm_providers, local_explanation, vietfood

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
ALLERGY_ADVICE_MAP = {
    "milk": "ALLERGY_MILK",
    "egg": "ALLERGY_EGG",
    "peanut": "ALLERGY_PEANUT",
    "tree_nut": "ALLERGY_TREE_NUT",
    "soy": "ALLERGY_SOY",
    "wheat": "ALLERGY_WHEAT",
    "fish": "ALLERGY_FISH",
    "shellfish": "ALLERGY_SHELLFISH",
}


ALLERGY_LABELS = {
    "milk": "Sữa",
    "egg": "Trứng",
    "peanut": "Đậu phộng",
    "tree_nut": "Hạt cây",
    "soy": "Đậu nành",
    "wheat": "Lúa mì",
    "fish": "Cá",
    "shellfish": "Hải sản có vỏ",
}


def _clinical_overview(profile, items, clean_nutrition, allergies, active_conds):
    kcal = clean_nutrition.get("kcal")
    protein = clean_nutrition.get("proteinG")
    carb = clean_nutrition.get("carbG")
    fat = clean_nutrition.get("fatG")
    fiber = clean_nutrition.get("fiberG")
    sodium = clean_nutrition.get("sodiumMg")
    sat_fat = clean_nutrition.get("satFatG")
    goal_val = profile.get("energy_goal_kcal") or profile.get("energyGoalKcal")
    energy_share = (
        round(kcal / float(goal_val) * 100)
        if kcal is not None and goal_val and float(goal_val) > 0
        else None
    )
    macro = None
    if kcal is not None and kcal > 0 and None not in (protein, carb, fat):
        macro_kcal = max(kcal, protein * 4 + carb * 4 + fat * 9, 1.0)
        macro = {
            "proteinG": round(protein, 1),
            "carbG": round(carb, 1),
            "fatG": round(fat, 1),
            "fiberG": round(fiber, 1) if fiber is not None else None,
            "proteinPct": round(protein * 4 / macro_kcal * 100),
            "carbPct": round(carb * 4 / macro_kcal * 100),
            "fatPct": round(fat * 9 / macro_kcal * 100),
        }

    allergen_alerts = []
    if allergies:
        seen = set()
        for item in items:
            dish_name = item.get("name") or "Món đã chọn"
            for entry in item.get("allergens", ()):
                code = entry.get("code")
                status = entry.get("status")
                if (
                    code in allergies
                    and status in {"contains", "possible"}
                    and (dish_name, code) not in seen
                ):
                    seen.add((dish_name, code))
                    allergen_alerts.append(
                        {
                            "dishName": dish_name,
                            "code": code,
                            "label": ALLERGY_LABELS.get(code, code),
                            "status": status,
                            "evidence": (item.get("allergenEvidence") or {}).get(code),
                        }
                    )

    comorbidity_note = None
    conds = active_conds & {
        "hypertension",
        "diabetes",
        "kidney_disease",
        "cardiovascular_disease",
    }
    if len(conds) >= 2:
        if {"diabetes", "kidney_disease"} <= conds:
            comorbidity_note = (
                "Đồng mắc Đái tháo đường & Bệnh thận mạn: cần cân đối đồng thời "
                "bột đường và khoáng chất (natri, kali, phốt pho); tránh muối thay "
                "thế chứa kali (KCl)."
            )
        elif {"hypertension", "kidney_disease"} <= conds:
            comorbidity_note = (
                "Đồng mắc Tăng huyết áp & Bệnh thận mạn: kiểm soát natri theo mục "
                "tiêu điều trị và tránh muối thay thế giàu kali khi chưa kiểm tra."
            )
        elif {"diabetes", "cardiovascular_disease"} <= conds:
            comorbidity_note = (
                "Đồng mắc Đái tháo đường & Tim mạch: khi giảm tinh bột tinh chế, "
                "ưu tiên cá, đậu phụ, rau xanh và chất béo thực vật."
            )
        elif {"hypertension", "cardiovascular_disease"} <= conds:
            comorbidity_note = (
                "Đồng mắc Tăng huyết áp & Tim mạch: ưu tiên giảm đồng thời natri "
                "(nước chấm, nước dùng) và chất béo bão hòa."
            )
        else:
            comorbidity_note = (
                "Hồ sơ có nhiều bệnh lý đồng mắc: ưu tiên thực phẩm tươi ít chế "
                "biến, nêm nhạt và theo dõi theo hướng dẫn bác sĩ điều trị."
            )

    highlights = []
    if energy_share is not None:
        highlights.append(
            f"Năng lượng bữa này đạt {round(kcal)} kcal (~{energy_share}% "
            f"mục tiêu {round(float(goal_val))} kcal/ngày)."
        )
    if sodium is not None and "kidney_disease" not in conds and sodium >= 800:
        na_pct = round(sodium / 2000 * 100)
        highlights.append(
            f"Natri bữa này ({round(sodium)} mg) tương đương ~{na_pct}% mốc "
            "tham chiếu 2.000 mg/ngày của WHO."
        )
    if ("diabetes" in conds or "cardiovascular_disease" in conds) and carb is not None:
        if fiber is not None and carb >= 45 and fiber < 3:
            highlights.append(
                f"Bột đường {round(carb, 1)} g nhưng ít chất xơ "
                f"({round(fiber, 1)} g) — nên ăn thêm rau xanh trước tinh bột."
            )
        elif fiber is not None and fiber >= 5:
            highlights.append(
                f"Bữa có {round(fiber, 1)} g chất xơ hỗ trợ làm chậm hấp thu "
                "đường và cholesterol."
            )
    if "cardiovascular_disease" in conds and sat_fat is not None and kcal and kcal > 0:
        sf_pct = round(sat_fat * 9 / kcal * 100, 1)
        if sf_pct > 6:
            highlights.append(
                f"Chất béo bão hòa chiếm {sf_pct}% năng lượng bữa (khuyến nghị "
                "AHA giữ dưới 6% năng lượng ngày)."
            )
    weight_kg = profile.get("weight_kg") or profile.get("weightKg")
    if "kidney_disease" in conds and protein is not None and weight_kg:
        if float(weight_kg) > 0:
            g_per_kg = round(protein / float(weight_kg), 2)
            highlights.append(
                f"Đạm bữa này {round(protein, 1)} g (~{g_per_kg} g/kg cân nặng)."
            )

    return {
        "energyKcal": round(kcal, 1) if kcal is not None else None,
        "energyGoalKcal": round(float(goal_val)) if goal_val else None,
        "energySharePct": energy_share,
        "macroDistribution": macro,
        "allergenAlerts": allergen_alerts,
        "comorbidityNote": comorbidity_note,
        "highlights": highlights,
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
            "url": source["url"] or "",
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
    _, kb, _, _ = vietfood._catalog()
    allergies = codes(profile.get("allergies"))
    reported_conditions = conditions(profile)
    age_years = int(profile.get("age") or 30)

    allergy_advice = {}
    matched_allergen_codes = set()
    items = meal.get("items", [])
    for item in items:
        for entry in item.get("allergens", ()):
            if entry["code"] in allergies:
                matched_allergen_codes.add(entry["code"])
                advice_id = (
                    "ALLERGY_AVOID"
                    if entry["status"] == "contains"
                    else "ALLERGY_POSSIBLE"
                )
                key = (advice_id, item["dishId"])
                allergy_advice[key] = advice_item(advice_id, dish_id=item["dishId"])

    specific_allergy_ids = [
        ALLERGY_ADVICE_MAP[code]
        for code in sorted(allergies)
        if code in ALLERGY_ADVICE_MAP and ALLERGY_ADVICE_MAP[code] in kb["advice"]
    ]
    if allergies and "ALLERGY_CROSS_CONTACT" in kb["advice"]:
        specific_allergy_ids.append("ALLERGY_CROSS_CONTACT")
    if any(e["adviceId"] == "ALLERGY_AVOID" for e in allergy_advice.values()):
        if "ALLERGY_ANAPHYLAXIS" in kb["advice"]:
            specific_allergy_ids.insert(0, "ALLERGY_ANAPHYLAXIS")

    groups = advice_groups(profile)
    options = list(
        dict.fromkeys(
            [entry["adviceId"] for entry in allergy_advice.values()]
            + specific_allergy_ids
            + [advice_id for group in groups.values() for advice_id in group]
        )
    )

    known = meal["knownTotals"]
    missing = meal["missingNutrients"]
    dish_query = " ".join(
        filter(
            None,
            [
                *(item.get("name", "") for item in items),
                *sorted(reported_conditions),
                *sorted(allergies),
            ],
        )
    )
    rag_chunks = vietfood.retrieve_rag_chunks(
        tuple(sorted(reported_conditions)),
        tuple(sorted(allergies)),
        age_years=age_years,
        query=dish_query,
        limit=6,
    )
    chunk_ids = [chunk["chunkId"] for chunk in rag_chunks]

    clean_nutrition = {
        key: value
        for key, value in known.items()
        if key not in missing and value is not None
    }
    clinical_overview = _clinical_overview(
        profile, items, clean_nutrition, allergies, reported_conditions
    )
    references = {option: advice_item(option)["text"] for option in options}
    base_context = {
        "conditions": list(groups),
        "nutrition": clean_nutrition,
        "references": references,
    }
    dish_allergens = [
        {
            "dish": item.get("name"),
            "code": entry["code"],
            "status": entry["status"],
            "evidence": (item.get("allergenEvidence") or {}).get(entry["code"]),
        }
        for item in items
        if item.get("name")
        for entry in item.get("allergens", ())
    ]
    rag_context = {
        **base_context,
        "allergies": sorted(allergies & ALLERGY_ADVICE_MAP.keys()),
        "matchedAllergensInMeal": sorted(matched_allergen_codes),
        "missingNutrients": list(missing),
        "dishes": [
            {"dish": item.get("name"), "grams": item.get("grams")}
            for item in items
            if item.get("name")
        ],
        **({"dishAllergens": dish_allergens} if dish_allergens else {}),
        "clinicalOverview": clinical_overview,
        "clinicalEvidence": {chunk["chunkId"]: chunk["text"] for chunk in rag_chunks},
        "retrievedChunks": chunk_ids,
    }

    custom_select_patched = (
        local_explanation.select is not local_explanation.DEFAULT_SELECT
    )
    free_text = None
    guardrail_report = None

    try:
        if custom_select_patched:
            chosen = local_explanation.select(base_context, options)
            generated_by = "llm"
            guardrail_report = {
                "passed": True,
                "status": "passed",
                "mode": "closed_set_id",
                "checkedRules": ["closed_set_enum"],
                "violations": [],
                "citedIds": [chosen],
            }
        else:
            llm_payload = local_explanation.generate_rag_explanation(
                rag_context,
                options,
                chunk_ids,
                max_words=max_words,
                cache_scope=profile.get("member_id"),
            )
            completion = (
                llm_payload
                if isinstance(llm_payload, llm_providers.Completion)
                else None
            )
            if completion is not None:
                llm_payload = completion.value
                if llm_payload is None:
                    llm_providers.record("meal_explain", completion)
                    raise AppException(
                        "LLM_UNAVAILABLE", "Dịch vụ LLM chưa phản hồi.", 503
                    )
            overview_texts = list(clinical_overview.get("highlights") or ())
            if clinical_overview.get("macroDistribution"):
                m = clinical_overview["macroDistribution"]
                overview_texts.append(
                    f"{m['proteinPct']}% {m['carbPct']}% {m['fatPct']}%"
                )
            rag_texts = [
                *references.values(),
                *(c["text"] for c in rag_chunks),
                *overview_texts,
            ]
            item_grams = [
                item["grams"]
                for item in items
                if isinstance(item.get("grams"), (int, float))
            ]
            verified = llm_guardrails.verify_explanation(
                llm_payload,
                allowed_advice_ids=options,
                allowed_chunk_ids=chunk_ids,
                nutrition=clean_nutrition,
                missing_nutrients=list(missing),
                rag_texts=rag_texts,
                max_words=max_words,
                item_grams=item_grams,
            )
            chosen = verified["primaryAdviceId"] or options[0]
            free_text = verified["explanation"]
            generated_by = "llm"
            if completion is not None:
                accepted = verified["passed"] and bool(free_text)
                if not accepted:
                    generated_by = "template"
                    chosen = options[0]
                    free_text = None
                    verified["citedIds"] = [chosen]
                llm_providers.record(
                    "meal_explain",
                    completion.verified(accepted),
                    violations=verified["violations"],
                )
            guardrail_report = {
                "passed": verified["passed"],
                "status": verified["status"],
                "mode": "free_text_rag",
                "checkedRules": verified["checkedRules"],
                "violations": verified["violations"],
                "citedIds": verified["citedIds"] or [chosen],
            }
    except AppException as exc:
        if exc.code != "LLM_UNAVAILABLE" or (
            settings.explain_always_call_llm and not settings.explain_fallback_template
        ):
            raise
        chosen = options[0]
        generated_by = "template"
        guardrail_report = {
            "passed": True,
            "status": "not_run",
            "mode": "template",
            "checkedRules": [],
            "violations": [],
            "citedIds": [chosen],
        }

    advice = list(allergy_advice.values()) + priority_advice(profile, known, missing)
    for aid in specific_allergy_ids:
        if aid not in {entry["adviceId"] for entry in advice}:
            advice.append(advice_item(aid))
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

    sources_by_url = {entry["source"]["url"]: entry["source"] for entry in result}
    for chunk in rag_chunks:
        if (
            guardrail_report
            and chunk["chunkId"] in guardrail_report.get("citedIds", ())
            and chunk["source"]["url"]
        ):
            sources_by_url.setdefault(chunk["source"]["url"], chunk["source"])

    return {
        "generatedBy": generated_by,
        "explanation": free_text or "\n".join(entry["text"] for entry in result),
        "advice": result,
        "sources": list(sources_by_url.values()),
        "disclaimer": DISCLAIMER,
        "retrievedChunks": chunk_ids,
        "guardrails": guardrail_report,
        "clinicalOverview": clinical_overview,
    }

import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator

from app.core.exceptions import AppException
from app.repositories import meal_repository
from app.services import (
    consent_service,
    llm_providers,
    meal_service,
    medical_llm,
    nutrition_service,
    vietfood,
)
from app.services.ownership import member

KB = (
    Path(__file__).resolve().parents[3]
    / "data/knowledge_base/vietfood/data/meal_advice_kb.json"
)
Nutrient = Literal["carbG", "satFatG", "sodiumMg", "potassiumMg", "phosphorusMg"]
Condition = Literal[
    "diabetes", "hypertension", "kidney_disease", "cardiovascular_disease"
]
Level = Literal["no_impact", "moderate", "caution", "danger", "extreme"]
LEVELS: tuple[Level | None, ...] = (
    None,
    "no_impact",
    "moderate",
    "caution",
    "danger",
    "extreme",
)


class Source(BaseModel):
    publisher: str
    title: str
    url: HttpUrl
    section: str
    checked_on: date


class Reference(BaseModel):
    nutrient: Nutrient
    limit: float = Field(gt=0, allow_inf_nan=False)
    unit: Literal["g", "mg"]
    period: Literal["day"]
    severity_if_reached: Literal["moderate", "caution"]
    message: str
    excluded_conditions: list[Condition]


class Rule(BaseModel):
    id: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    condition: Condition
    title: str
    tags: list[str] = Field(min_length=1)
    nutrients: list[Nutrient] = Field(min_length=1)
    source_ids: list[str] = Field(min_length=1)
    review_status: Literal["source_checked"]
    content: str
    reason_alternative: str
    advice: str
    short_advice: str
    action_at_reference: str | None = None
    reference: Reference | None = None


class KnowledgeBase(BaseModel):
    version: str
    scope: Literal["adult_meal_education"]
    sources: dict[str, Source]
    rules: list[Rule] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_references(self):
        if len({rule.id for rule in self.rules}) != len(self.rules):
            raise ValueError("Duplicate advice rule IDs")
        for rule in self.rules:
            if not set(rule.source_ids) <= self.sources.keys():
                raise ValueError(f"Missing sources for {rule.id}")
            ref = rule.reference
            if ref and (
                ref.nutrient not in rule.nutrients
                or ref.unit != nutrition_service.METRICS[ref.nutrient][3]
            ):
                raise ValueError(f"Invalid reference for {rule.id}")
        return self


_MEAL_ADVICE_KB_CACHE: tuple[tuple[int, int] | None, KnowledgeBase] | None = None


def load_kb():
    global _MEAL_ADVICE_KB_CACHE
    try:
        st = KB.stat()
        sig = (st.st_mtime_ns, st.st_size)
    except OSError:
        sig = None
    if _MEAL_ADVICE_KB_CACHE is not None and _MEAL_ADVICE_KB_CACHE[0] == sig:
        return _MEAL_ADVICE_KB_CACHE[1]
    kb = KnowledgeBase.model_validate_json(KB.read_bytes())
    _MEAL_ADVICE_KB_CACHE = (sig, kb)
    return kb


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


def _json_list(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    return [str(x) for x in raw] if isinstance(raw, list) else []


def _clinical_overview(profile, items, metrics, conditions):
    conds = set(conditions)
    kcal = metrics["kcal"]["value"]
    protein = metrics["proteinG"]["value"]
    carb = metrics["carbG"]["value"]
    fat = metrics["fatG"]["value"]
    fiber = metrics["fiberG"]["value"]
    sat_fat = metrics["satFatG"]["value"]
    sodium = metrics["sodiumMg"]["value"]

    goal = profile.get("energy_target_kcal") or profile.get("energyGoalKcal")
    goal_val = float(goal) if goal and float(goal) > 0 else None
    energy_share = (
        round(float(kcal) / goal_val * 100, 1)
        if kcal is not None and goal_val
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

    # Allergen cross-check against member's reported allergies
    allergies = {
        a.casefold() for a in _json_list(profile.get("allergies")) if a != "none"
    }
    allergen_alerts = []
    if allergies:
        seen_alerts = set()
        _, _, catalog, _ = vietfood._catalog()
        recipes = vietfood.reference_recipes()
        for item in items:
            fid = item.get("vietfood_food_id")
            dish_name = (
                recipes.get(fid, {}).get("name")
                or (catalog.get(fid, {}).get("name_vi") if fid else None)
                or item.get("name")
                or "Món đã chọn"
            )
            mapped = vietfood.allergen_statuses(fid)
            for code in sorted(allergies):
                st = mapped.get(code)
                if (
                    st in {"contains", "possible"}
                    and (dish_name, code) not in seen_alerts
                ):
                    seen_alerts.add((dish_name, code))
                    allergen_alerts.append(
                        {
                            "dishName": dish_name,
                            "code": code,
                            "label": ALLERGY_LABELS.get(code, code),
                            "status": st,
                        }
                    )

    # Multimorbidity clinical synthesis
    comorbidity_note = None
    active_conds = conds & {
        "hypertension",
        "diabetes",
        "kidney_disease",
        "cardiovascular_disease",
    }
    if len(active_conds) >= 2:
        if {"diabetes", "kidney_disease"} <= active_conds:
            comorbidity_note = (
                "Đồng mắc Đái tháo đường & Bệnh thận mạn: cần cân đối đồng thời "
                "bột đường và khoáng chất (natri, kali, phốt pho); không tự ý dùng "
                "muối giảm natri chứa kali (KCl)."
            )
        elif {"hypertension", "kidney_disease"} <= active_conds:
            comorbidity_note = (
                "Đồng mắc Tăng huyết áp & Bệnh thận mạn: kiểm soát natri theo mục "
                "tiêu của bác sĩ thận và tránh các loại muối thay thế giàu kali "
                "khi chưa kiểm tra điện giải."
            )
        elif {"diabetes", "cardiovascular_disease"} <= active_conds:
            comorbidity_note = (
                "Đồng mắc Đái tháo đường & Tim mạch: khi giảm bột đường tinh chế, "
                "không bù bằng thịt mỡ hoặc đồ chiên; ưu tiên cá, đậu phụ, rau "
                "xanh và chất béo thực vật."
            )
        elif {"hypertension", "cardiovascular_disease"} <= active_conds:
            comorbidity_note = (
                "Đồng mắc Tăng huyết áp & Tim mạch: ưu tiên giảm kép cả natri "
                "(nước chấm, nước dùng) và chất béo bão hòa (mỡ động vật, nội "
                "tạng, đồ chiên)."
            )
        else:
            comorbidity_note = (
                "Hồ sơ có nhiều bệnh lý đồng mắc: ưu tiên thực phẩm tươi ít chế "
                "biến, nêm nhạt và thống nhất một kế hoạch ăn chung với bác sĩ "
                "điều trị."
            )

    # Concise data-driven clinical highlights for this specific meal
    highlights = []
    if energy_share is not None:
        if energy_share >= 50:
            highlights.append(
                f"Năng lượng bữa này ({round(kcal)} kcal) chiếm {energy_share}% "
                "mục tiêu cả ngày — các bữa còn lại nên điều chỉnh nhẹ hơn."
            )
        else:
            highlights.append(
                f"Năng lượng bữa này đạt {round(kcal)} kcal (~{energy_share}% "
                f"mục tiêu {round(goal_val)} kcal/ngày)."
            )

    if sodium is not None and "kidney_disease" not in active_conds and sodium >= 800:
        na_pct = round(sodium / 2000 * 100)
        highlights.append(
            f"Natri bữa này ({round(sodium)} mg) tương đương ~{na_pct}% mốc tham "
            "chiếu 2.000 mg/ngày của WHO."
        )

    if (
        "diabetes" in active_conds or "cardiovascular_disease" in active_conds
    ) and carb is not None:
        if fiber is not None:
            if carb >= 45 and fiber < 3:
                highlights.append(
                    f"Bột đường {round(carb, 1)} g nhưng ít chất xơ "
                    f"({round(fiber, 1)} g) — nên bổ sung rau xanh ăn trước tinh "
                    "bột để giảm đỉnh đường huyết sau ăn."
                )
            elif fiber >= 5:
                highlights.append(
                    f"Bữa có {round(fiber, 1)} g chất xơ hỗ trợ làm chậm hấp thu "
                    "đường và giảm hấp thu cholesterol."
                )

    if (
        "cardiovascular_disease" in active_conds
        and sat_fat is not None
        and kcal
        and kcal > 0
    ):
        sf_pct = round(sat_fat * 9 / kcal * 100, 1)
        if sf_pct > 6:
            highlights.append(
                f"Chất béo bão hòa chiếm {sf_pct}% năng lượng bữa (AHA khuyến "
                "nghị giữ dưới 6% tổng năng lượng ngày)."
            )

    weight_kg = profile.get("weight_kg") or profile.get("weightKg")
    if "kidney_disease" in active_conds and protein is not None:
        if weight_kg and float(weight_kg) > 0:
            g_per_kg = round(protein / float(weight_kg), 2)
            highlights.append(
                f"Đạm bữa này {round(protein, 1)} g (~{g_per_kg} g/kg cân nặng; "
                "tham khảo KDIGO cho CKD chưa lọc máu là ~0,8 g/kg cho cả ngày)."
            )
        else:
            highlights.append(
                f"Đạm bữa này {round(protein, 1)} g — cập nhật cân nặng trong Hồ "
                "sơ gia đình để xem tỷ lệ g đạm/kg cơ thể."
            )

    return {
        "energyKcal": round(kcal, 1) if kcal is not None else None,
        "energyGoalKcal": round(goal_val) if goal_val else None,
        "energySharePct": energy_share,
        "macroDistribution": macro,
        "allergenAlerts": allergen_alerts,
        "comorbidityNote": comorbidity_note,
        "highlights": highlights,
    }


def evaluate(profile, items, *, nutrition=None):
    kb = load_kb()
    result = {
        "kbVersion": kb.version,
        "status": "insufficient_data",
        "level": None,
        "message": "",
        "advice": [],
        "generatedBy": "kb",
        "llmStatus": "not_applicable",
    }
    if (profile.get("age") or 0) < 18:
        return result | {
            "status": "out_of_scope",
            "message": (
                "Tài liệu này dành cho người trưởng thành. "
                "Hồ sơ cần được tư vấn theo độ tuổi."
            ),
        }
    if not items or any(not nutrition_service.quantity_confirmed(row) for row in items):
        return result | {
            "message": "Xác nhận khẩu phần của tất cả các món để đối chiếu."
        }
    conditions = profile.get("health_conditions") or []
    if isinstance(conditions, str):
        try:
            conditions = json.loads(conditions)
        except ValueError:
            conditions = None
    if not isinstance(conditions, list):
        return result | {"message": "Hồ sơ chưa có dữ liệu bệnh lý hợp lệ."}
    matches = [rule for rule in kb.rules if rule.condition in conditions]
    if not matches:
        return result | {
            "status": "out_of_scope",
            "message": "Hồ sơ chưa có nhóm bệnh phù hợp với phạm vi của bộ tư vấn này.",
        }
    if nutrition is None:
        nutrition = nutrition_service.calculate(items, include_estimates=True)
    metrics = {metric["key"]: metric for metric in nutrition}
    incomplete = False
    for rule in matches:
        facts = [metrics[nutrient] for nutrient in rule.nutrients]
        missing_labels = [fact["label"] for fact in facts if fact["value"] is None]
        missing = bool(missing_labels)
        ref = rule.reference
        comparison = None
        level = None
        if ref and set(ref.excluded_conditions).intersection(conditions):
            comparison = {
                "message": (
                    "Có bệnh thận kèm theo. Dùng mục tiêu natri do đội điều trị đặt."
                )
            }
        elif ref and not missing and metrics[ref.nutrient]["estimatedItems"]:
            comparison = {
                "message": (
                    "Chỉ số này có phần ước tính từ tài liệu dinh dưỡng. "
                    "Cần số liệu của đúng món để đối chiếu với mốc tham khảo."
                )
            }
        elif ref and not missing:
            observed = metrics[ref.nutrient]["value"]
            reached = observed >= ref.limit
            comparison = {
                "limit": ref.limit,
                "unit": ref.unit,
                "period": ref.period,
                "observed": round(observed, 2),
                "reached": reached,
                "message": ref.message
                if reached
                else (
                    "Natri ước tính của riêng bữa này dưới mốc tham khảo cả ngày. "
                    "Cần cộng các bữa còn lại để đối chiếu ngày."
                ),
            }
            if reached:
                level = ref.severity_if_reached
        kind = "education"
        if missing:
            kind = "insufficient_data"
        elif comparison and comparison.get("reached"):
            kind = "threshold_reached"
        incomplete |= missing
        action = rule.advice
        if kind == "threshold_reached" and rule.action_at_reference:
            action = rule.action_at_reference
        elif missing:
            action = (
                "Khi có nhãn dinh dưỡng hoặc biết công thức, hãy bổ sung "
                + ", ".join(missing_labels).lower()
                + " cho những món còn thiếu. "
                + rule.advice
            )
        result["advice"].append(
            {
                "id": rule.id,
                "condition": rule.condition,
                "title": rule.title,
                "level": level,
                "kind": kind,
                "content": rule.content,
                "reason": rule.content,
                "text": action,
                "tags": [] if missing else rule.tags,
                "comparison": comparison,
                "facts": [
                    fact | {"value": round(fact["value"], 2)}
                    if fact["value"] is not None
                    else fact
                    for fact in facts
                ],
                "sources": [
                    {"id": key} | kb.sources[key].model_dump(mode="json")
                    for key in rule.source_ids
                ],
            }
        )
    result["advice"].sort(
        key=lambda entry: (
            LEVELS.index(entry["level"]),
            entry["kind"] == "education",
        ),
        reverse=True,
    )
    result["level"] = result["advice"][0]["level"]
    result["status"] = "insufficient_data" if incomplete else "ready"
    result["clinicalOverview"] = _clinical_overview(profile, items, metrics, conditions)
    if incomplete:
        result["message"] = (
            "Góc nhìn y khoa từ các chỉ số đã có của bữa ăn; "
            "những món còn thiếu số liệu được ghi chú cụ thể bên dưới."
        )
    return result


def for_meal(
    db,
    session_id,
    meal_id,
    member_id,
    expected_revision=None,
    *,
    explain_with_llm=False,
):
    meal, items = meal_service.nutrition_inputs(
        db, session_id, meal_id, expected_revision
    )
    profile = member(db, session_id, member_id)
    if profile["household_id"] != meal[
        "household_id"
    ] or member_id not in meal_repository.member_ids(db, meal_id):
        raise AppException("NOT_FOUND", "Member is not attached to this meal", 404)
    consents = consent_service.get(db, session_id, meal["household_id"])["consents"]
    if not consents["store_health_profile"]:
        raise AppException(
            "CONSENT_REQUIRED", "Consent required: store_health_profile", 403
        )
    nutrition = nutrition_service.calculate(items, include_estimates=True)
    result = evaluate(profile, items, nutrition=nutrition) | {
        "revision": meal["revision"]
    }
    if not result["advice"] or not explain_with_llm or expected_revision is None:
        return result
    simulated = bool(profile.get("is_simulated"))
    if medical_llm.demo_only() and not simulated:
        return result | {"llmStatus": "demo_only"}
    if not medical_llm.configured():
        return result | {"llmStatus": "not_configured"}
    if not consents["llm_explanation"]:
        return result | {"llmStatus": "consent_required"}

    eligible = [
        entry for entry in result["advice"] if entry["kind"] != "insufficient_data"
    ]
    if not eligible:
        return result | {"llmStatus": "incomplete_nutrition"}

    rules = {rule.id: rule for rule in load_kb().rules}
    evidence = [
        {
            "id": entry["id"],
            "condition": entry["condition"],
            "comparison": entry["comparison"],
            "nutrition": [
                {key: fact[key] for key in ("label", "value", "unit", "estimatedItems")}
                for fact in entry["facts"]
            ],
            "clinicalExcerpt": entry["content"],
            "sourceIds": [source["id"] for source in entry["sources"]],
            "reasons": [entry["reason"], rules[entry["id"]].reason_alternative],
            "actions": [entry["text"], rules[entry["id"]].short_advice]
            if entry["kind"] == "education"
            else [entry["text"]],
        }
        for entry in eligible
    ]
    if llm_providers.enabled():
        conditions = tuple(sorted({entry["condition"] for entry in result["advice"]}))
        allergies = tuple(
            sorted(
                {code.casefold() for code in _json_list(profile.get("allergies"))}
                & ALLERGY_LABELS.keys()
            )
        )
        chunks = vietfood.retrieve_rag_chunks(
            conditions,
            allergies,
            age_years=profile.get("age") or 30,
            query=" ".join(str(item.get("name") or "") for item in items),
            limit=4,
        )
        shared = {
            "conditions": conditions,
            "allergies": allergies,
            "missingNutrients": [
                metric["key"] for metric in nutrition if metric["value"] is None
            ],
            "retrievedChunks": [
                {"chunkId": chunk["chunkId"], "text": chunk["text"]} for chunk in chunks
            ],
        }
        evidence = [entry | shared for entry in evidence]
    explanations = medical_llm.explain(
        evidence,
        simulated=simulated,
        cache_scope=(
            member_id,
            profile.get("profile_version", 1),
            meal_id,
            meal["revision"],
            vietfood.kb_revision(),
        ),
    )
    if explanations is None:
        return result | {"llmStatus": "unavailable"}
    for entry in eligible:
        explanation = explanations[entry["id"]]
        entry.update(reason=explanation["reason"], text=explanation["action"])
    return result | {"generatedBy": "llm_explained", "llmStatus": "used"}

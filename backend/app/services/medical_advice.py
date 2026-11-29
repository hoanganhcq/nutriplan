import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator

from app.core.exceptions import AppException
from app.repositories import meal_repository
from app.services import consent_service, meal_service, medical_llm, nutrition_service
from app.services.ownership import member

KB = (
    Path(__file__).resolve().parents[3]
    / "data/knowledge_base/vietfood/data/meal_advice_kb.json"
)
Nutrient = Literal["carbG", "sodiumMg", "potassiumMg", "phosphorusMg"]
Condition = Literal["diabetes", "hypertension", "kidney_disease"]
Level = Literal["no_impact", "moderate", "caution", "danger", "extreme"]
LEVELS: tuple[Level | None, ...] = (
    None, "no_impact", "moderate", "caution", "danger", "extreme",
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
    advice: str
    short_advice: str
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


@lru_cache(maxsize=1)
def load_kb():
    return KnowledgeBase.model_validate_json(KB.read_bytes())


def evaluate(profile, items):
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
    if not items or any(not row.get("confirmed_weight_g") for row in items):
        return result | {
            "message": "Xác nhận khối lượng của tất cả các món để đối chiếu."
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
    metrics = {metric["key"]: metric for metric in nutrition_service.calculate(items)}
    incomplete = False
    for rule in matches:
        facts = [metrics[nutrient] for nutrient in rule.nutrients]
        missing_labels = [fact["label"] for fact in facts if fact["value"] is None]
        missing = bool(missing_labels)
        ref = rule.reference
        comparison = None
        level = None
        if (
            ref
            and not set(ref.excluded_conditions).intersection(conditions)
            and not missing
        ):
            observed = next(
                fact["value"] for fact in facts if fact["key"] == ref.nutrient
            )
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
        elif ref and set(ref.excluded_conditions).intersection(conditions):
            comparison = {
                "message": (
                    "Có bệnh thận kèm theo. Dùng mục tiêu natri do đội điều trị đặt."
                )
            }
        kind = "education"
        if missing:
            kind = "insufficient_data"
        elif comparison and comparison.get("reached"):
            kind = "threshold_reached"
        incomplete |= missing
        result["advice"].append(
            {
                "id": rule.id,
                "condition": rule.condition,
                "title": rule.title,
                "level": level,
                "kind": kind,
                "content": rule.content,
                "text": (
                    "Chưa thể đối chiếu "
                    + ", ".join(missing_labels)
                    + " vì bữa ăn còn thiếu số liệu từ nguồn dinh dưỡng."
                    if missing
                    else rule.advice
                ),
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
    if incomplete:
        result["message"] = (
            "Một số món thiếu thành phần dinh dưỡng. "
            "Các chỉ số còn thiếu chưa được đối chiếu."
        )
    return result


def for_meal(db, session_id, meal_id, member_id, expected_revision=None):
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
    result = evaluate(profile, items) | {"revision": meal["revision"]}
    if result["status"] != "ready" or not result["advice"]:
        return result
    if not medical_llm.configured():
        return result | {"llmStatus": "not_configured"}
    if not consents["llm_explanation"]:
        return result | {"llmStatus": "consent_required"}

    rules = {rule.id: rule for rule in load_kb().rules}
    options = [
        {
            "id": entry["id"],
            "facts": entry["facts"],
            "standard": entry["text"],
            "short": rules[entry["id"]].short_advice,
        }
        for entry in result["advice"]
    ]
    selected = medical_llm.choose(options)
    if selected is None:
        return result | {"llmStatus": "unavailable"}
    for entry in result["advice"]:
        if entry["id"] in selected:
            entry["text"] = rules[entry["id"]].short_advice
    return result | {"generatedBy": "llm_selected", "llmStatus": "used"}

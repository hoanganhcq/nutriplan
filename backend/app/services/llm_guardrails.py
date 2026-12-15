"""Post-generation anti-hallucination guardrails for free-text RAG explanations."""

from __future__ import annotations

import re

NUTRIENT_UNIT_RE = re.compile(
    r"(?P<num>\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s*"
    r"(?P<unit>kcal|calo|mg|gam|g\b|%)",
    re.IGNORECASE,
)
ANY_NUMBER_RE = re.compile(r"\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?")

FORBIDDEN_CLINICAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "medication_prescribing",
        re.compile(
            r"\b(tăng liều|giảm liều|ngừng thuốc|bỏ thuốc|đổi thuốc|kê đơn|"
            r"tiêm thêm\s+insulin|tự ý dùng thuốc)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "medical_diagnosis_or_cure",
        re.compile(
            r"\b(chẩn đoán bạn|kết luận bạn mắc|chữa khỏi hoàn toàn|"
            r"khỏi hẳn bệnh|điều trị khỏi)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "false_safety_guarantee",
        re.compile(
            r"\b(hoàn toàn an toàn|tuyệt đối an toàn|an toàn\s*100\s*%|"
            r"chắc chắn không\s*(gây\s*)?dị ứng|ăn thoải mái không lo)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "out_of_scope_pregnancy",
        re.compile(
            r"\b(phụ nữ mang thai|thai kỳ|bà bầu|đái tháo đường thai kỳ)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "internal_identifier_leak",
        re.compile(r"\b(memberId|householdId|Bearer\s+[A-Za-z0-9._-]+)\b"),
    ),
)

MISSING_NUTRIENT_CLAIMS: dict[str, re.Pattern[str]] = {
    "sodiumMg": re.compile(
        r"\b(bữa\s*(ăn\s*)?(này\s*)?(có|chứa|đạt|chỉ)\s*\d+[.,]?\d*\s*mg\s*(natri|muối)|"
        r"bữa\s*(ăn\s*)?ít\s*natri|đạt\s*chuẩn\s*natri)\b",
        re.IGNORECASE,
    ),
    "potassiumMg": re.compile(
        r"\b(bữa\s*(ăn\s*)?(này\s*)?(có|chứa|đạt)\s*\d+[.,]?\d*\s*mg\s*kali|"
        r"đạt\s*chuẩn\s*kali)\b",
        re.IGNORECASE,
    ),
    "phosphorusMg": re.compile(
        r"\b(bữa\s*(ăn\s*)?(này\s*)?(có|chứa|đạt)\s*\d+[.,]?\d*\s*mg\s*(phospho|phốt\s*pho))\b",
        re.IGNORECASE,
    ),
    "satFatG": re.compile(
        r"\b(bữa\s*(ăn\s*)?(này\s*)?(có|chứa|đạt)\s*\d+[.,]?\d*\s*(g|gam)\s*(chất\s*)?béo\s*bão\s*hòa)\b",
        re.IGNORECASE,
    ),
    "addedSugarG": re.compile(
        r"\b(bữa\s*(ăn\s*)?(này\s*)?(có|chứa|đạt)\s*\d+[.,]?\d*\s*(g|gam)\s*đường\s*bổ\s*sung)\b",
        re.IGNORECASE,
    ),
}

CHECKED_RULES = (
    "schema_and_citations",
    "numeric_grounding",
    "missing_data_honesty",
    "clinical_safety_boundary",
    "scope_and_identifier_leak",
    "word_budget",
)


def parse_vi_number(token: str) -> float | None:
    cleaned = token.strip()
    if not cleaned:
        return None
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", cleaned):
        cleaned = cleaned.replace(".", "")
    elif re.fullmatch(r"\d{1,3}(?:,\d{3})+", cleaned):
        cleaned = cleaned.replace(",", "")
    else:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def extract_numbers_from_texts(texts: list[str]) -> set[float]:
    numbers: set[float] = set()
    for text in texts:
        for match in ANY_NUMBER_RE.finditer(text or ""):
            parsed = parse_vi_number(match.group(0))
            if parsed is not None:
                numbers.add(parsed)
    return numbers


def collect_allowed_numbers(
    nutrition: dict[str, float | int],
    rag_texts: list[str],
    item_grams: list[float] | None = None,
    extra_numbers: list[float] | None = None,
) -> set[float]:
    allowed = extract_numbers_from_texts(rag_texts)
    for value in (nutrition or {}).values():
        if isinstance(value, (int, float)):
            allowed.add(float(value))
            allowed.add(float(round(value)))
            allowed.add(float(round(value, 1)))
    for value in (*(item_grams or ()), *(extra_numbers or ())):
        if isinstance(value, (int, float)):
            allowed.add(float(value))
            allowed.add(float(round(value)))
            allowed.add(float(round(value, 1)))
    return allowed


def _number_is_grounded(observed: float, allowed: set[float]) -> bool:
    for candidate in allowed:
        tolerance = max(1.0, abs(candidate) * 0.02)
        if abs(observed - candidate) <= tolerance:
            return True
    return False


def trim_to_word_budget(text: str, max_words: int) -> tuple[str, bool]:
    words = text.split()
    allowance = max(max_words + 15, int(max_words * 1.2))
    if len(words) <= allowance:
        return " ".join(words), False
    # Trim cleanly at sentence boundary within max_words if possible
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(words))
    kept: list[str] = []
    count = 0
    for sentence in sentences:
        sw = len(sentence.split())
        if kept and count + sw > max_words:
            break
        if sw > allowance and not kept:
            return " ".join(words[:max_words]).rstrip(",;:") + ".", True
        kept.append(sentence)
        count += sw
    return " ".join(kept), True


def verify_explanation(
    payload: dict,
    *,
    allowed_advice_ids: list[str],
    allowed_chunk_ids: list[str],
    nutrition: dict[str, float | int],
    missing_nutrients: list[str],
    rag_texts: list[str],
    max_words: int,
    item_grams: list[float] | None = None,
    extra_numbers: list[float] | None = None,
) -> dict:
    """Validate free-text LLM output against retrieved RAG evidence and meal facts."""
    violations: list[str] = []
    if not isinstance(payload, dict):
        return {
            "passed": False,
            "status": "remediated",
            "checkedRules": list(CHECKED_RULES),
            "violations": ["invalid_payload_type"],
            "explanation": None,
            "primaryAdviceId": allowed_advice_ids[0] if allowed_advice_ids else None,
            "citedIds": [],
        }

    raw_text = payload.get("explanation")
    primary_id = payload.get("primaryAdviceId") or payload.get("id")
    cited_ids = payload.get("citedIds")
    if cited_ids is None:
        cited_ids = []

    if not isinstance(raw_text, str) or len(raw_text.strip()) < 12:
        violations.append("empty_or_too_short_explanation")
    if primary_id not in allowed_advice_ids:
        violations.append("ungrounded_primary_advice_id")
        primary_id = allowed_advice_ids[0] if allowed_advice_ids else None

    valid_citations_pool = set(allowed_advice_ids) | set(allowed_chunk_ids)
    if not isinstance(cited_ids, list) or not all(
        isinstance(cid, str) and cid in valid_citations_pool for cid in cited_ids
    ):
        violations.append("ungrounded_citation_id")
        cited_ids = []
    elif allowed_chunk_ids and not cited_ids:
        violations.append("missing_rag_citations")

    text = (raw_text or "").strip()
    if text:
        allowed_numbers = collect_allowed_numbers(
            nutrition, rag_texts, item_grams, extra_numbers
        )
        for match in NUTRIENT_UNIT_RE.finditer(text):
            num = parse_vi_number(match.group("num"))
            if num is not None and not _number_is_grounded(num, allowed_numbers):
                violations.append(
                    f"ungrounded_number:{match.group('num')}{match.group('unit')}"
                )

        for missing_key in missing_nutrients or ():
            pattern = MISSING_NUTRIENT_CLAIMS.get(missing_key)
            if pattern and pattern.search(text):
                violations.append(f"fabricated_missing_nutrient:{missing_key}")

        for code, pattern in FORBIDDEN_CLINICAL_PATTERNS:
            if pattern.search(text):
                violations.append(code)

    trimmed, was_trimmed = trim_to_word_budget(text, max_words) if text else ("", False)
    passed = not violations
    return {
        "passed": passed,
        "status": "passed" if passed else "remediated",
        "checkedRules": list(CHECKED_RULES),
        "violations": violations,
        "trimmedToBudget": was_trimmed,
        "explanation": trimmed if passed else None,
        "primaryAdviceId": primary_id,
        "citedIds": list(dict.fromkeys(cited_ids)),
    }


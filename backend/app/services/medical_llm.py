import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from app.core.config import settings
from app.core.llm_privacy import private_context
from app.services import llm_guardrails, llm_providers
from app.services.llm_providers import NoRedirect

LOCAL_HOST = settings.local_llm_host
LOCAL_PORT = settings.local_llm_port
LOCAL_MODEL = settings.local_llm_model


def local_url():
    return llm_providers.local_url()


def demo_only():
    return settings.llm_provider == "tryflama_demo"


def _connection():
    if settings.llm_provider == "local_llama":
        key = settings.local_medical_llm_api_key
        secret = key.get_secret_value().strip() if key else ""
        return (local_url(), settings.local_llm_model, (secret,)) if secret else None
    if demo_only():
        url = settings.tryflama_demo_url or ""
        model = settings.tryflama_demo_model
        keys = (settings.tryflama_demo_api_key,)
    elif settings.llm_provider == "openai_compatible":
        base_url = (settings.openai_base_url or "").rstrip("/")
        url = f"{base_url}/chat/completions"
        model = settings.openai_model
        keys = (
            settings.openai_api_key,
            settings.openai_api_key_backup,
            settings.openai_api_keys,
        )
    else:
        url = settings.medical_llm_url or ""
        model = settings.medical_llm_model
        keys = (settings.medical_llm_api_key,)
    secrets = tuple(
        dict.fromkeys(
            key.strip()
            for value in keys
            if value
            for key in value.get_secret_value().split(",")
            if key.strip()
        )
    )
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    if (
        secrets
        and model
        and parsed.scheme == "https"
        and parsed.hostname
        and parsed.username is None
        and not parsed.query
        and not parsed.fragment
    ):
        return url, model, secrets
    return None


def configured():
    if llm_providers.enabled():
        return any(llm_providers.provider(name) for name in llm_providers.order())
    return _connection() is not None


def explain(evidence, *, simulated=False, cache_scope=None):
    """Compose reasons and actions supported by retrieved evidence."""
    if demo_only():
        if not simulated:
            return None
        evidence = [
            {key: rule[key] for key in ("id", "clinicalExcerpt", "reasons", "actions")}
            for rule in evidence
        ]
    if llm_providers.enabled():
        return _managed_explain(evidence, cache_scope)
    evidence = private_context(evidence)
    connection = _connection()
    if connection is None:
        return None
    url, model, secrets = connection
    local = settings.llm_provider == "local_llama"
    instructions = (
        "Explain these adult meal results in Vietnamese. Use the clinical "
        "excerpts, any backend comparisons, and the permitted sentences. "
        "Choose one reason verbatim from reasons and one action verbatim from actions "
        "for each rule. Choose the most useful action for the comparison outcome. "
        "Return only JSON with key explanations, an array of objects with "
        "exactly id, reason and action. Include each supplied rule once."
    )
    response_format = {"type": "json_object"}
    if local:
        instructions = (
            "Select the best reason and action for each rule using "
            "the comparison, nutrition "
            "and clinical excerpt. The lists reasons and actions start at index 0. "
            "Return one JSON object keyed by rule ID. Each value contains the integer "
            "indices reason and action. Only select from the provided options."
        )
        response_format = _local_response_format(evidence)
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": instructions,
            },
            {"role": "user", "content": json.dumps(evidence, ensure_ascii=False)},
        ],
        "response_format": response_format,
    }
    if local:
        payload.update(max_tokens=256, temperature=0)
    elif "generativelanguage.googleapis.com" in url:
        payload["reasoning_effort"] = "none"
    body = json.dumps(payload).encode("utf-8")
    opener = (
        build_opener(NoRedirect(), ProxyHandler({}))
        if local
        else build_opener(NoRedirect())
    )
    for secret in secrets:
        request = Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {secret}",
            },
            method="POST",
        )
        try:
            with opener.open(request, timeout=30 if local else 20) as response:
                output = json.loads(response.read(65536))
            raw_content = (output["choices"][0]["message"]["content"] or "").strip()
            if raw_content.startswith("```"):
                lines = raw_content.splitlines()
                if len(lines) >= 2 and lines[-1].strip().startswith("```"):
                    raw_content = "\n".join(lines[1:-1]).strip()
            selection = json.loads(raw_content)
        except HTTPError as error:
            error.close()
            if error.code == 401:
                continue
            break
        except (URLError, OSError, ValueError, KeyError, IndexError, TypeError):
            break
        if local:
            return _local_explanations(selection, evidence)
        return _validated_explanations(selection, evidence)
    if not local and settings.llm_fallback_local:
        key = settings.local_medical_llm_api_key
        secret = key.get_secret_value().strip() if key else ""
        if secret:
            return _explain_local_fallback(evidence, secret)
    return None


def _managed_explain(evidence, cache_scope):
    safe_evidence = private_context(evidence)
    result = llm_providers.complete(
        "medical_advice",
        [
            {
                "role": "system",
                "content": (
                    "Chọn lý do và hành động tiếng Việt có sẵn cho từng quy tắc. "
                    "Dựa vào bệnh lý, dị ứng, nutrition, comparison, clinicalExcerpt "
                    "và retrievedChunks. Tôn trọng missingNutrients. "
                    "Không suy đoán, kê đơn, chỉnh thuốc hay cam đoan. "
                    "Trả một object JSON theo id của các quy tắc. Mỗi id có hai khóa "
                    "reason và action là chỉ số nguyên từ 0 trong danh sách tương ứng."
                ),
            },
            {"role": "user", "content": json.dumps(safe_evidence, ensure_ascii=False)},
        ],
        lambda selection: _local_explanations(selection, safe_evidence),
        max_tokens=640,
        cache_scope=cache_scope,
        schema=_selection_schema(safe_evidence),
    )
    if result.value is not None:
        for rule in safe_evidence:
            key = rule["id"]
            selected = result.value[key]
            report = llm_guardrails.verify_explanation(
                {
                    "explanation": f"{selected['reason']} {selected['action']}",
                    "primaryAdviceId": key,
                    "citedIds": [key],
                },
                allowed_advice_ids=[key],
                allowed_chunk_ids=[],
                nutrition={
                    str(i): fact["value"]
                    for i, fact in enumerate(rule.get("nutrition", []))
                    if isinstance(fact.get("value"), (int, float))
                },
                missing_nutrients=rule.get("missingNutrients", []),
                rag_texts=[
                    rule.get("clinicalExcerpt", ""),
                    *rule["reasons"],
                    *rule["actions"],
                    *(chunk["text"] for chunk in rule.get("retrievedChunks", [])),
                ],
                max_words=160,
            )
            if not report["passed"]:
                result = result.verified(False)
                break
        else:
            result = result.verified(True)
    llm_providers.record("medical_advice", result)
    return result.value


def _explain_local_fallback(evidence, secret):
    instructions = (
        "Select the best reason and action for each rule using "
        "the comparison, nutrition and clinical excerpt. The lists reasons and "
        "actions start at index 0. Return one JSON object keyed by rule ID. "
        "Each value contains the integer indices reason and action."
    )
    payload = {
        "model": settings.local_llm_model,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": json.dumps(evidence, ensure_ascii=False)},
        ],
        "response_format": _local_response_format(evidence),
        "max_tokens": 256,
        "temperature": 0,
    }
    req = Request(
        local_url(),
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {secret}",
        },
        method="POST",
    )
    opener = build_opener(NoRedirect(), ProxyHandler({}))
    try:
        with opener.open(req, timeout=15) as response:
            output = json.loads(response.read(65536))
        selection = json.loads(output["choices"][0]["message"]["content"])
    except (HTTPError, URLError, OSError, ValueError, KeyError, IndexError, TypeError):
        return None
    return _local_explanations(selection, evidence)


def _selection_schema(evidence):
    properties = {
        rule["id"]: {
            "type": "object",
            "properties": {
                key: {"type": "integer", "enum": list(range(len(rule[key + "s"])))}
                for key in ("reason", "action")
            },
            "required": ["reason", "action"],
            "additionalProperties": False,
        }
        for rule in evidence
    }
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _local_response_format(evidence):
    return {"type": "json_object", "schema": _selection_schema(evidence)}


def _local_explanations(selection, evidence):
    if not isinstance(selection, dict) or set(selection) != {
        rule["id"] for rule in evidence
    }:
        return None
    result = {}
    for rule in evidence:
        key = rule["id"]
        picked = selection[key]
        if not isinstance(picked, dict) or set(picked) != {"reason", "action"}:
            return None
        result[key] = {}
        for field in ("reason", "action"):
            index = picked[field]
            options = rule[field + "s"]
            if type(index) is not int or not 0 <= index < len(options):
                return None
            result[key][field] = options[index]
    return result


def _validated_explanations(selection, evidence):
    if not isinstance(selection, dict) or set(selection) != {"explanations"}:
        return None
    rows = selection["explanations"]
    if not isinstance(rows, list) or len(rows) != len(evidence):
        return None
    allowed = {rule["id"]: rule for rule in evidence}
    result = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "reason", "action"}:
            return None
        key = row["id"]
        if not isinstance(key, str) or key not in allowed or key in result:
            return None
        rule = allowed[key]
        if row["reason"] not in rule["reasons"] or row["action"] not in rule["actions"]:
            return None
        result[key] = {"reason": row["reason"], "action": row["action"]}
    return result

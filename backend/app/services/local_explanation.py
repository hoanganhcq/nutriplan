import json
from collections import OrderedDict
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from app.core.config import settings
from app.core.exceptions import AppException
from app.core.llm_privacy import private_context
from app.services import llm_providers, medical_llm

HOST = settings.local_llm_host
PORT = settings.local_llm_port
MODEL = settings.local_llm_model
_EXPLAIN_CACHE: OrderedDict[str, dict] = OrderedDict()
_CACHE_MAX = 128


def clear_cache():
    """Flush local explanation cache when KB or context changes."""
    _EXPLAIN_CACHE.clear()


def request(path, *, payload=None, timeout):
    headers = {}
    key = settings.local_medical_llm_api_key
    if key:
        headers["Authorization"] = f"Bearer {key.get_secret_value()}"
    method = "POST" if payload is not None else "GET"
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    with closing(
        HTTPConnection(
            settings.local_llm_host, settings.local_llm_port, timeout=timeout
        )
    ) as connection:
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        if response.status != 200:
            raise HTTPException(f"Local model returned HTTP {response.status}")
        return json.loads(response.read(65536))


DEFAULT_REQUEST = request


def _use_remote() -> bool:
    return settings.llm_provider in {"openai_compatible", "https"} or (
        settings.llm_provider is None and settings.medical_llm_url is not None
    )


def _strip_json_fences(raw_text: str) -> str:
    text = (raw_text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2 and lines[-1].strip().startswith("```"):
            text = "\n".join(lines[1:-1]).strip()
    return text


def _remote_call(messages, *, max_tokens=56):
    connection = medical_llm._connection()
    if connection is None:
        return None
    url, model, secrets = connection
    payload = {
        "model": model,
        "messages": messages,
        "response_format": {"type": "json_object"},
        "max_tokens": max_tokens,
        "temperature": 0,
    }
    if "generativelanguage.googleapis.com" in url:
        payload["reasoning_effort"] = "none"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    opener = build_opener(medical_llm.NoRedirect())
    for secret in secrets:
        req = Request(
            url,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {secret}",
            },
            method="POST",
        )
        try:
            with opener.open(req, timeout=20) as response:
                data = json.loads(response.read(65536))
                content = data["choices"][0]["message"]["content"]
                data["choices"][0]["message"]["content"] = _strip_json_fences(content)
                return data
        except HTTPError as error:
            error.close()
            if error.code == 401:
                continue
            return None
        except (URLError, OSError, ValueError, KeyError, IndexError, TypeError):
            return None
    return None


def status():
    try:
        return "ok" if request("/health", timeout=0.5).get("status") == "ok" else "down"
    except (OSError, HTTPException, ValueError, AttributeError):
        return "down"


def select(context, options):
    return _choose(
        context,
        {"id": options},
        "Select the most relevant Vietnamese nutrition advice ID from references. "
        "Consider nutrition, reported conditions and allergen matches.",
    )["id"]


DEFAULT_SELECT = select


def select_menu(context, menus, advice):
    choice = _choose(
        context,
        {"id": menus, "adviceId": advice},
        "Pick the best eligible meal for the diners and a relevant advice ID. "
        "Consider the reported needs and taste matches. Return both JSON keys.",
    )
    return choice["id"], choice["adviceId"]


def generate_rag_explanation(
    context, options, chunk_ids, *, max_words=160, cache_scope=None
):
    """Generate a natural Vietnamese explanation strictly grounded in RAG context."""
    valid_citations = list(dict.fromkeys([*options, *chunk_ids]))
    target_words = min(int(max_words), 160)
    instruction = (
        "Bạn là chuyên gia dinh dưỡng đang trực tiếp tư vấn cho người trưởng thành "
        "(>=18 tuổi, không mang thai). Hãy viết 3–4 câu tiếng Việt tự nhiên theo đúng "
        f"văn phong lời khuyên thực tế, gần gũi và hữu ích (tối đa {target_words} từ), "
        "không viết kiểu liệt kê khô khan:\n"
        "(a) Nhận xét nhanh giá trị dinh dưỡng chính của bữa ăn kèm số liệu thật từ "
        "context.nutrition, context.dishes và context.clinicalOverview (nêu tổng kcal, "
        "cơ cấu đạm–bột đường–béo/chất xơ và chỉ tên món đóng góp chính nếu có);\n"
        "(b) Đưa ra lời khuyên hành động cụ thể dựa trên bệnh lý (nếu có) và dị ứng "
        "trong hồ sơ (dùng DUY NHẤT kiến thức trong context.clinicalEvidence, "
        "context.references và context.dishAllergens): nói rõ bạn nên điều chỉnh cách "
        "ăn món nào ở bữa này (ví dụ: bớt nước dùng/nước chấm, tăng rau, chọn cách "
        "nêm không nước mắm, tránh món có dị nguyên) và gợi ý cân bằng cho bữa tiếp "
        "theo trong ngày.\n"
        "Nếu cảnh báo dị ứng ở trạng thái possible do nước mắm hoặc gia vị nêm/chấm, "
        "hãy khuyên rõ bản thân rau/thịt không phải cá mà cần dặn không nêm nước mắm "
        "hoặc bỏ nước chấm trước khi ăn.\n"
        "Quy tắc chống ảo giác bắt buộc: "
        "(1) Chỉ sử dụng con số có trong context.nutrition, context.dishes, "
        "context.clinicalOverview, context.clinicalEvidence hoặc context.references; "
        "không tự bịa, ước lượng hay tự cộng trừ số mới. "
        "(2) Không suy đoán giá trị cho chỉ số nằm trong missingNutrients. "
        "(3) Không chẩn đoán bệnh, không kê đơn hay khuyên chỉnh liều thuốc, "
        "không cam kết an toàn tuyệt đối. "
        "(4) Trả về đúng JSON gồm explanation, primaryAdviceId và citedIds (1–3 mã)."
    )
    messages = [
        {"role": "system", "content": instruction},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "context": private_context(context),
                    "allowedPrimaryAdviceIds": options,
                    "allowedCitedIds": valid_citations,
                },
                ensure_ascii=False,
                separators=(",", ":"),
            ),
        },
    ]
    schema = {
        "type": "object",
        "properties": {
            "explanation": {"type": "string"},
            "primaryAdviceId": {"type": "string", "enum": options},
            "citedIds": {
                "type": "array",
                "items": {"type": "string", "enum": valid_citations},
            },
        },
        "required": ["explanation", "primaryAdviceId", "citedIds"],
        "additionalProperties": False,
    }
    max_tokens = min(520, max(240, int(max_words * 3.4)))
    if llm_providers.enabled():

        def shape(answer):
            if (
                isinstance(answer.get("explanation"), str)
                and isinstance(answer.get("primaryAdviceId"), str)
                and isinstance(answer.get("citedIds"), list)
            ):
                return answer
            return None

        return llm_providers.complete(
            "meal_explain",
            messages,
            shape,
            max_tokens=max_tokens,
            cache_scope=cache_scope,
            schema=schema,
        )

    cache_key = None
    if request is DEFAULT_REQUEST and not _use_remote():
        cache_key = json.dumps(
            [cache_scope, messages[1]["content"], max_words],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        if cache_key in _EXPLAIN_CACHE:
            _EXPLAIN_CACHE.move_to_end(cache_key)
            return dict(_EXPLAIN_CACHE[cache_key])

    payload = {
        "model": settings.local_llm_model,
        "messages": messages,
        "response_format": {
            "type": "json_schema",
            "schema": {
                **schema,
                "properties": {
                    **schema["properties"],
                    "explanation": {"type": "string", "minLength": 12},
                },
            },
        },
        "max_tokens": max_tokens,
        "temperature": 0,
        "cache_prompt": True,
    }
    try:
        output = None
        if _use_remote():
            output = _remote_call(messages, max_tokens=max_tokens)
            if output is None and not settings.llm_fallback_local:
                raise HTTPException("Remote LLM returned no response")
        if output is None:
            output = request("/v1/chat/completions", payload=payload, timeout=25)
        parsed = json.loads(output["choices"][0]["message"]["content"])
        if isinstance(parsed, dict):
            if cache_key is not None:
                _EXPLAIN_CACHE[cache_key] = dict(parsed)
                if len(_EXPLAIN_CACHE) > _CACHE_MAX:
                    _EXPLAIN_CACHE.popitem(last=False)
            return parsed
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
        pass
    # Safety net: if free-text JSON failed, ask the active LLM for a compact ID pick.
    if options:
        picked = select(
            {
                "conditions": context.get("conditions", []),
                "nutrition": context.get("nutrition", {}),
                "references": context.get("references", {}),
            },
            options,
        )
        return {
            "explanation": context.get("references", {}).get(picked, ""),
            "primaryAdviceId": picked,
            "citedIds": [picked],
        }
    raise AppException(
        "LLM_UNAVAILABLE",
        "Thành phần nêu ý nghĩa yêu cầu LLM nhưng chưa nhận được phản hồi từ LLM.",
        503,
    )


def _choose(context, allowed, instruction):
    """Return only IDs from the caller's constrained response schema."""
    keys_hint = ", ".join(f'"{key}"' for key in allowed)
    full_instruction = (
        f"{instruction} Return ONLY a single JSON object with exact keys "
        f"{keys_hint}, picking each value verbatim from options[key]."
    )
    messages = [
        {"role": "system", "content": full_instruction},
        {
            "role": "user",
            "content": json.dumps(
                {"context": private_context(context), "options": allowed},
                ensure_ascii=False,
                separators=(",", ":"),
            ),
        },
    ]
    schema = {
        "type": "object",
        "properties": {
            key: {"type": "string", "enum": values} for key, values in allowed.items()
        },
        "required": list(allowed),
        "additionalProperties": False,
    }

    def validated(choice):
        if (
            isinstance(choice, dict)
            and choice.keys() == allowed.keys()
            and all(choice[key] in options for key, options in allowed.items())
        ):
            return choice
        return None

    if llm_providers.enabled():
        result = llm_providers.complete(
            "menu_choice", messages, validated, schema=schema, max_tokens=320
        )
        llm_providers.record("menu_choice", result)
        if result.value is not None:
            return result.value
        raise AppException(
            "LLM_UNAVAILABLE", "Chưa nhận được lựa chọn LLM hợp lệ.", 503
        )

    payload = {
        "model": settings.local_llm_model,
        "messages": messages,
        "response_format": {"type": "json_schema", "schema": schema},
        "max_tokens": 56,
        "temperature": 0,
        "cache_prompt": True,
    }
    try:
        output = None
        if _use_remote():
            output = _remote_call(messages, max_tokens=56)
            if output is None and not settings.llm_fallback_local:
                raise HTTPException("Remote LLM returned no response")
        if output is None:
            output = request("/v1/chat/completions", payload=payload, timeout=10)
        choice = json.loads(output["choices"][0]["message"]["content"])
        if validated(choice) is not None:
            return choice
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
        pass
    raise AppException(
        "LLM_UNAVAILABLE",
        "Thành phần nêu ý nghĩa yêu cầu LLM nhưng chưa nhận được phản hồi từ LLM.",
        503,
    )

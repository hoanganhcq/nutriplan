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
        "Bạn là chuyên gia tư vấn dinh dưỡng thân thiện cho người trưởng thành "
        "(>=18 tuổi, không mang thai). Hãy viết 3–5 câu tiếng Việt tự nhiên, "
        f"mạch lạc và dễ hiểu (tối đa {target_words} từ) kết hợp hài hòa 2 ý: "
        "(a) giải thích ý nghĩa các chỉ số dinh dưỡng nổi bật của bữa ăn (năng "
        "lượng kcal, cân đối đạm–bột đường–béo, chất xơ, natri/đường/kali...) "
        "dựa trên context.nutrition và context.clinicalOverview; "
        "(b) đưa ra lời khuyên thiết thực theo bệnh lý và dị ứng dựa DUY NHẤT "
        "trên context.clinicalEvidence, context.references và "
        "context.dishAllergens. Nếu có cảnh báo dị ứng trạng thái possible do "
        "nước mắm hoặc gia vị nêm/chấm, hãy nói rõ bản thân rau/thịt không phải "
        "dị nguyên mà tùy cách chế biến. Quy tắc bắt buộc: (1) Không tự bịa "
        "bất kỳ con số hay mốc giới hạn nào ngoài context. Nếu nêu lượng dinh "
        "dưỡng, sao đúng giá trị và đơn vị từ context.nutrition, không ước đoán "
        "hay quy đổi; có thể giải thích định tính. (2) Nếu chỉ số nằm "
        "trong missingNutrients thì không suy đoán giá trị của nó; (3) Không "
        "chẩn đoán bệnh, không kê đơn hay khuyên chỉnh liều thuốc, không cam kết "
        "an toàn tuyệt đối; (4) Trả về đúng JSON ngắn gọn gồm explanation, "
        "primaryAdviceId và citedIds (chọn 1–3 mã)."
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
    max_tokens = min(640, max(260, int(max_words * 4.5)))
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
            [messages[1]["content"], max_words],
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
    messages = [
        {"role": "system", "content": instruction},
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

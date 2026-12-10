import json
from contextlib import closing
from http.client import HTTPConnection, HTTPException

from app.core.config import settings
from app.core.exceptions import AppException

HOST = settings.local_llm_host
PORT = settings.local_llm_port
MODEL = settings.local_llm_model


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
    with closing(HTTPConnection(HOST, PORT, timeout=timeout)) as connection:
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        if response.status != 200:
            raise HTTPException(f"Local model returned HTTP {response.status}")
        return json.loads(response.read(65536))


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


def select_menu(context, menus, advice):
    choice = _choose(
        context,
        {"id": menus, "adviceId": advice},
        "Pick the best eligible meal for the diners and a relevant advice ID. "
        "Consider the reported needs and taste matches. Return both JSON keys.",
    )
    return choice["id"], choice["adviceId"]


def _choose(context, allowed, instruction):
    """Return only IDs from the caller's constrained response schema."""
    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": instruction,
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"context": context, "options": allowed},
                    ensure_ascii=False,
                    separators=(",", ":"),
                ),
            },
        ],
        "response_format": {
            "type": "json_schema",
            "schema": {
                "type": "object",
                "properties": {
                    key: {"type": "string", "enum": values}
                    for key, values in allowed.items()
                },
                "required": list(allowed),
                "additionalProperties": False,
            },
        },
        "max_tokens": 56,
        "temperature": 0,
        "cache_prompt": False,
    }
    try:
        output = request("/v1/chat/completions", payload=payload, timeout=10)
        choice = json.loads(output["choices"][0]["message"]["content"])
        if (
            isinstance(choice, dict)
            and choice.keys() == allowed.keys()
            and all(choice[key] in options for key, options in allowed.items())
        ):
            return choice
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
        pass
    raise AppException(
        "LLM_UNAVAILABLE", "Không nhận được phản hồi từ LLM cục bộ.", 503
    )

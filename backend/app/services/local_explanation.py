import json
from contextlib import closing
from http.client import HTTPConnection, HTTPException

from app.core.config import settings
from app.core.exceptions import AppException

HOST = "127.0.0.1"
PORT = 8081
MODEL = "nutriplan-local"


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


def select(level, options):
    """Send only the result category and fixed wording to the local model."""
    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": "Choose the Vietnamese sentence that best explains the "
                "assessment status. Return only a JSON object with an index.",
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"status": level, "options": dict(enumerate(options))},
                    ensure_ascii=False,
                ),
            },
        ],
        "response_format": {
            "type": "json_schema",
            "schema": {
                "type": "object",
                "properties": {"index": {"type": "integer", "enum": list(range(len(options)))}},
                "required": ["index"],
                "additionalProperties": False,
            },
        },
        "max_tokens": 24,
        "temperature": 0,
        "cache_prompt": False,
    }
    try:
        output = request("/v1/chat/completions", payload=payload, timeout=10)
        choice = json.loads(output["choices"][0]["message"]["content"])["index"]
        if type(choice) is int and 0 <= choice < len(options):
            return options[choice]
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
        pass
    raise AppException("LLM_UNAVAILABLE", "Không nhận được phản hồi từ LLM cục bộ.", 503)

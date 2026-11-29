import json
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.core.config import settings


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def configured():
    try:
        url = urlsplit(settings.medical_llm_url or "")
    except ValueError:
        return False
    return bool(
        settings.medical_llm_api_key
        and settings.medical_llm_model
        and url.scheme == "https"
        and url.hostname
        and not url.username
    )


def choose(options):
    """Allow the model to select approved wording without editing medical claims."""
    secret = settings.medical_llm_api_key.get_secret_value()
    payload = {
        "model": settings.medical_llm_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Select which entries should use their short Vietnamese wording, "
                    "keeping standard wording when detail helps explain the facts. "
                    "Return only a JSON object with key shortIds containing rule IDs. "
                    "Never generate new advice, numbers, severities, or sources."
                ),
            },
            {"role": "user", "content": json.dumps(options, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_object"},
    }
    request = Request(
        settings.medical_llm_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {secret}",
        },
        method="POST",
    )
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            output = json.loads(response.read(65536))
        selection = json.loads(output["choices"][0]["message"]["content"])
        if not isinstance(selection, dict) or set(selection) != {"shortIds"}:
            return None
        ids = selection["shortIds"]
        allowed = {row["id"] for row in options}
        if isinstance(ids, list) and all(
            isinstance(key, str) and key in allowed for key in ids
        ):
            return set(ids)
    except (URLError, OSError, ValueError, KeyError, IndexError, TypeError):
        pass
    return None

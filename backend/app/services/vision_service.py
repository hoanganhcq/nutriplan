import base64
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import settings
from app.core.exceptions import AppException


def mode():
    return settings.vision_provider


def recognize(images, reference_object=None, portion_method=None):
    """Return provider detections; never invent food labels in production."""
    if settings.vision_provider == "mock" and settings.environment in {"test", "demo"}:
        try:
            detections = json.loads(settings.vision_mock_detections)
        except ValueError as exc:
            raise AppException(
                "VISION_UNAVAILABLE", "Mock detections are invalid", 503
            ) from exc
        if not isinstance(detections, list):
            raise AppException("VISION_UNAVAILABLE", "Mock detections are invalid", 503)
        return detections, ["Demo vision mode; detections are mocked"]
    if settings.vision_provider != "http" or not settings.vision_url:
        raise AppException(
            "VISION_UNAVAILABLE", "Vision provider is not configured", 503
        )
    body = request_prediction(images, reference_object, portion_method)
    detections = body.get("detections") if isinstance(body, dict) else None
    if not isinstance(detections, list) or len(detections) > 100:
        raise AppException("VISION_UNAVAILABLE", "Vision response is invalid", 502)
    return detections, []


def uses_vietfood_http():
    return mode() == "http" and settings.vision_http_contract == "vietfood-v1"


def request_prediction(images, reference_object=None, portion_method=None):
    payload = {
        "images": [
            {"mimeType": mime, "base64": base64.b64encode(content).decode("ascii")}
            for mime, content in images
        ],
        "referenceObject": reference_object,
        "portionMethod": portion_method or "reference_object",
    }
    request = Request(
        settings.vision_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            **(
                {"Authorization": f"Bearer {settings.vision_api_key}"}
                if settings.vision_api_key
                else {}
            ),
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=settings.vision_timeout_seconds) as response:
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise ValueError("Vision response too large")
            return json.loads(raw)
    except (HTTPError, URLError, OSError, TimeoutError, ValueError) as exc:
        raise AppException("VISION_UNAVAILABLE", "Vision provider failed", 502) from exc

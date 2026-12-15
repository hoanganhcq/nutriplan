import base64
import json
import math
from urllib.error import HTTPError, URLError
from urllib.request import Request

from app.core.config import settings
from app.core.exceptions import AppException
from app.core.vision_http import urlopen
from app.schemas.e2e import RecognitionRegion


def mode():
    return settings.vision_provider


def local_fallback_ready():
    if mode() != "http" or not settings.vision_http_fallback_local:
        return False
    from app.services import vietfood

    return vietfood.available()


def http_failure_reason(error):
    upstream = error.__cause__
    if isinstance(upstream, HTTPError):
        return f"http_{upstream.code}"
    if isinstance(upstream, URLError):
        upstream = upstream.reason
    if isinstance(upstream, TimeoutError):
        return "timeout"
    if isinstance(upstream, ValueError):
        return "invalid_response"
    return "vision_unavailable"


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
    return validated_detections(body, len(images))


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
    timeout = settings.vision_timeout_seconds
    if local_fallback_ready():
        timeout = min(timeout, 8)
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise ValueError("Vision response too large")
            return json.loads(raw)
    except (HTTPError, URLError, OSError, TimeoutError, ValueError) as exc:
        raise AppException("VISION_UNAVAILABLE", "Vision provider failed", 502) from exc


def validated_detections(body, image_count):
    detections = body.get("detections") if isinstance(body, dict) else None
    if not isinstance(detections, list) or len(detections) > 100:
        raise AppException("VISION_UNAVAILABLE", "Vision response is invalid", 502)
    # Strict validation prevents malformed providers from causing a 500 or
    # silently confirming experimental portions. Existing generic providers work.
    vietfood = any(isinstance(d, dict) and "vietfoodClassId" in d for d in detections)
    for d in detections:
        if (
            not isinstance(d, dict)
            or not isinstance(d.get("name"), str)
            or len(d["name"]) > 200
        ):
            raise AppException("VISION_UNAVAILABLE", "Vision response is invalid", 502)
        for field in ("grams", "confidence"):
            value = d.get(field)
            if value is not None and (
                type(value) not in (int, float)
                or not math.isfinite(value)
                or not 0 <= value <= (1 if field == "confidence" else 10000)
            ):
                raise AppException(
                    "VISION_UNAVAILABLE", "Vision response is invalid", 502
                )
        if vietfood and (
            type(d.get("vietfoodClassId")) is not int
            or not 0 <= d["vietfoodClassId"] < 68
            or d.get("confidence") is None
        ):
            raise AppException("VISION_UNAVAILABLE", "Vision response is invalid", 502)
        if d.get("bbox") is not None:
            try:
                region = RecognitionRegion(
                    image_index=d.get("imageIndex", 0), bbox=d["bbox"]
                )
                if region.image_index >= image_count:
                    raise ValueError(
                        "Detection references an image outside the request"
                    )
            except ValueError as exc:
                raise AppException(
                    "VISION_UNAVAILABLE", "Vision response is invalid", 502
                ) from exc
    allowed = {
        "PORTION_UNVALIDATED",
        "KB_MAPPING_UNRESOLVED",
        "MAX_DETECTIONS_REACHED",
        "INVALID_BOX_SKIPPED",
        "INVALID_MASS_PREDICTION",
    }
    warnings = body.get("warnings", [])
    if not isinstance(warnings, list):
        raise AppException("VISION_UNAVAILABLE", "Vision response is invalid", 502)
    return detections, sorted(
        {w for w in warnings if isinstance(w, str) and w in allowed}
    )

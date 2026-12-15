"""Image preparation and transport for the internal visual reviewer."""

import base64
import json
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from io import BytesIO

from PIL import Image, ImageOps

VISION_MODEL = "nutriplan-yolo-review"


def normalized_image(source):
    try:
        with Image.open(source) as opened:
            if opened.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("Expected JPEG, PNG or WebP")
            if (
                opened.width * opened.height > 40_000_000
                or getattr(opened, "n_frames", 1) != 1
            ):
                raise ValueError("Expected a still image of at most 40 million pixels")
            oriented = ImageOps.exif_transpose(opened).convert("RGBA")
            background = Image.new("RGBA", oriented.size, "white")
            image = Image.alpha_composite(background, oriented).convert("RGB")
    except Image.DecompressionBombError as exc:
        raise ValueError("Image exceeds the pixel limit") from exc
    image.thumbnail((1280, 1280))
    return image


def image_bytes(image):
    output = BytesIO()
    image.save(output, format="JPEG", quality=92)
    return output.getvalue()


def request(path, payload=None):
    with closing(HTTPConnection("127.0.0.1", 8082, timeout=60)) as connection:
        body = (
            json.dumps(payload, ensure_ascii=False).encode("utf-8")
            if payload is not None
            else None
        )
        connection.request(
            "POST" if payload is not None else "GET",
            path,
            body,
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise HTTPException(f"Visual reviewer returned HTTP {response.status}")
        return json.loads(response.read(1024 * 1024))


def require_vision(send):
    capabilities = send("/props")
    modalities = (
        capabilities.get("modalities") if isinstance(capabilities, dict) else None
    )
    if not isinstance(modalities, dict) or modalities.get("vision") is not True:
        raise ValueError("The reviewer must support image input")


def image_part(jpeg):
    url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")
    return {"type": "image_url", "image_url": {"url": url}}


def review(messages, flags, *, send):
    payload = {
        "model": VISION_MODEL,
        "messages": messages,
        "response_format": {
            "type": "json_schema",
            "schema": {
                "type": "object",
                "properties": {key: {"type": "boolean"} for key in flags},
                "required": list(flags),
                "additionalProperties": False,
            },
        },
        "max_tokens": 96,
        "temperature": 0,
        "cache_prompt": False,
    }
    response = send("/v1/chat/completions", payload)
    decision = json.loads(response["choices"][0]["message"]["content"])
    if (
        not isinstance(decision, dict)
        or set(decision) != set(flags)
        or any(type(value) is not bool for value in decision.values())
    ):
        raise ValueError("Visual review did not return a valid decision")
    return ",".join(key for key in flags if not decision[key])

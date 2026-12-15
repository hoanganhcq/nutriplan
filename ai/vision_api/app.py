"""Standalone API: run using scripts/vision/Start-VisionApi.ps1 (one worker)."""

import asyncio
import base64
import binascii
import hmac
import json
import logging
import os
import re
import warnings
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from PIL import Image, UnidentifiedImageError
from starlette.concurrency import run_in_threadpool

from ai.src.vision.vietfood_adapter import FoodAdapter, normalized_bbox

ROOT = Path(__file__).resolve().parents[2]
MIMES = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
log = logging.getLogger(__name__)


def error(status, code):
    raise HTTPException(status, detail=code)


def create_app(model_factory=None):
    """Factory injection is test-only; the CLI always loads the real checkpoints."""
    api_key = os.environ.get("VISION_API_KEY", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,256}", api_key):
        raise RuntimeError("Set VISION_API_KEY to 43-256 URL-safe random characters")
    device = os.environ.get("VISION_DEVICE", "cpu")
    if not re.fullmatch(r"cpu|cuda(?::\d+)?", device):
        raise RuntimeError("VISION_DEVICE must be cpu or cuda:N")
    # Fixed hard ceilings. One image per request, no unbounded request queue.
    max_image = 3 * 1024 * 1024
    max_body = 4 * 1024 * 1024 + 64 * 1024
    max_pixels = 16_000_000
    slots = BoundedSemaphore(1)

    def load():
        if model_factory:
            return model_factory()
        import torch

        torch.set_num_threads(int(os.environ.get("VISION_CPU_THREADS", "2")))
        if device.startswith("cuda") and not torch.cuda.is_available():
            raise RuntimeError("Configured CUDA is unavailable")
        os.environ["YOLO_OFFLINE"] = "true"
        os.environ["YOLO_AUTOINSTALL"] = "false"
        config = ROOT / ".dev-logs/ultralytics"
        config.mkdir(parents=True, exist_ok=True)
        os.environ["YOLO_CONFIG_DIR"] = str(config)
        from ultralytics import settings

        settings.update({"sync": False})
        model = FoodAdapter(
            ROOT / "ai/models/vietfood", device=device, max_pixels=max_pixels
        )
        model.predict(Image.new("RGB", (640, 640), "white"))
        return model

    @asynccontextmanager
    async def lifespan(app):
        app.state.model = None
        try:
            app.state.model = await run_in_threadpool(load)
            log.info("VietFood loaded and warmed; portion estimates require review")
        except Exception:  # noqa: BLE001 -- model boundary must remain unavailable, not crash health
            # Do not log requests, images, API keys, or third-party exception text.
            log.error(
                "VietFood initialization failed; check dependencies/checkpoints/device"
            )
        yield
        app.state.model = None

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.model = None

    async def authenticate(request: Request):
        supplied = request.headers.get("authorization", "")
        if not hmac.compare_digest(supplied.encode(), f"Bearer {api_key}".encode()):
            error(401, "UNAUTHORIZED")

    @app.exception_handler(HTTPException)
    async def http_error(_request, exc):
        return JSONResponse(
            {"error": {"code": exc.detail}},
            status_code=exc.status_code,
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/health", dependencies=[Depends(authenticate)])
    async def health():
        return {"status": "ok"}

    @app.get("/ready", dependencies=[Depends(authenticate)])
    async def ready():
        if app.state.model is None:
            error(503, "VISION_NOT_READY")
        return {"status": "ok", "provider": "vietfood", "maxImages": 1}

    def infer(content, mime):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(content)) as image:
                    if (
                        image.format != MIMES[mime]
                        or getattr(image, "n_frames", 1) != 1
                    ):
                        error(422, "INVALID_IMAGE")
                    if image.width * image.height > max_pixels:
                        error(413, "IMAGE_TOO_LARGE")
                    image.verify()
            result = app.state.model.predict(content)
        except HTTPException:
            raise
        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
        ):
            error(422, "INVALID_IMAGE")
        except Exception:  # noqa: BLE001 -- isolate third-party model failures from HTTP responses
            log.error("VietFood inference failed")
            error(503, "VISION_UNAVAILABLE")
        # Compatible HTTP envelope, plus an optional class ID for safe KB candidates.
        # Never select a nutrition record automatically from an ambiguous class.
        response_warnings = list(result["warnings"])
        if len(result["detections"]) > 100:
            response_warnings.append("MAX_DETECTIONS_REACHED")
        return {
            "detections": [
                {
                    "name": d["label"],
                    "entityType": "DISH",
                    "confidence": d["confidence"],
                    "grams": d["portion"]["estimated_mass_g"],
                    "vietfoodClassId": d["dataset_class_id"],
                    "imageIndex": 0,
                    "bbox": normalized_bbox(d["bbox_xyxy"], result["image"]),
                }
                for d in result["detections"][:100]
            ],
            "warnings": response_warnings,
        }

    @app.post("/predict", dependencies=[Depends(authenticate)])
    async def predict(request: Request):
        if app.state.model is None:
            error(503, "VISION_NOT_READY")
        if not slots.acquire(blocking=False):
            error(429, "VISION_BUSY")
        try:
            if request.headers.get("content-encoding"):
                error(415, "JSON_REQUIRED")
            if (
                request.headers.get("content-type", "").split(";")[0].strip()
                != "application/json"
            ):
                error(415, "JSON_REQUIRED")
            raw = bytearray()
            try:
                async with asyncio.timeout(10):
                    async for chunk in request.stream():
                        if len(raw) + len(chunk) > max_body:
                            error(413, "REQUEST_TOO_LARGE")
                        raw.extend(chunk)
            except TimeoutError:
                error(408, "UPLOAD_TIMEOUT")
            try:
                payload = json.loads(raw)
                images = payload["images"]
                if not isinstance(images, list) or len(images) != 1:
                    error(422, "ONE_IMAGE_REQUIRED")
                mime, encoded = images[0]["mimeType"], images[0]["base64"]
                if mime not in MIMES or not isinstance(encoded, str):
                    error(422, "INVALID_IMAGE")
                if len(encoded) > 4 * ((max_image + 2) // 3):
                    error(413, "IMAGE_TOO_LARGE")
                content = base64.b64decode(encoded, validate=True)
            except (ValueError, KeyError, TypeError, IndexError, binascii.Error):
                error(422, "INVALID_PAYLOAD")
            if not content or len(content) > max_image:
                error(413, "IMAGE_TOO_LARGE")
            # run_in_threadpool shields the worker on client disconnect: the slot is
            # held until actual inference ends, not merely until HTTP timeout.
            return await run_in_threadpool(infer, content, mime)
        finally:
            slots.release()

    return app


# Uvicorn --factory avoids reading secrets/importing a model during unit discovery.
def app():
    return create_app()

"""Internal HTTP inference with a staging-tested, versioned detector."""

import asyncio
import base64
import binascii
import hmac
import json
import logging
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from PIL import Image

from ai.src.vision import model_registry as models
from ai.src.vision.vietfood_adapter import FoodAdapter

logger = logging.getLogger("uvicorn.error")
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_REQUEST_BYTES = 4 * ((MAX_IMAGE_BYTES + 2) // 3) + 4096


class ServingModels:
    def __init__(self, registry, channel, pin=None, device="cpu"):
        self.registry = registry
        self.channel = channel
        self.pin = models.version_id(pin) if pin else None
        self.device = device
        self.contract = models.serving_contract()
        self.active = None

    def checked_model(self, package, version):
        model = FoodAdapter(package, device=self.device)
        prediction = model.predict(models.FIXTURE)
        recognized = {row["dataset_class_id"] for row in prediction["detections"]}
        if (
            prediction["model"]["recognition_sha256"] != version
            or not {5, 16}.issubset(recognized)
        ):
            raise ValueError("Smoke fixture must retain banh trang and bun rieu")
        return model

    def activate(self, version):
        if self.active and self.active[0] == version:
            return
        if version == models.bundled_version():
            model = self.checked_model(models.PACKAGE, version)
        else:
            with TemporaryDirectory(prefix="vietfood-release-") as work:
                package = Path(work)
                for name in (
                    "config.json",
                    "classes.json",
                    "models/portion_foodcnn_v2.pt",
                ):
                    target = package / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    copyfile(models.PACKAGE / name, target)
                weights = package / models.DETECTOR
                self.registry.download(version, weights)
                manifest = json.loads((models.PACKAGE / "manifest.json").read_text())
                entry = next(
                    row for row in manifest["files"] if row["path"] == models.DETECTOR
                )
                entry.update(sha256=version, bytes=weights.stat().st_size)
                (package / "manifest.json").write_text(
                    json.dumps(manifest), encoding="utf-8"
                )
                model = self.checked_model(package, version)
        self.active = (version, model)
        logger.info("Serving VietFood checkpoint %s", version)

    def refresh(self):
        version = self.pin
        if not version and self.registry:
            release, _ = self.registry.read_json(models.release_key(self.channel))
            if release is None:
                return
            if release.get("contract") != self.contract:
                raise ValueError("Release targets a different serving contract")
            models.validate_release(release)
            version = models.version_id(release["version"])
            if self.channel == "production":
                proof, _ = self.registry.read_json(
                    models.receipt_key(version, self.contract)
                )
                if proof != {
                    "version": version,
                    "contract": self.contract,
                    "smoke": "passed",
                }:
                    raise ValueError(
                        "Production checkpoint is missing its staging receipt"
                    )
        if not version:
            return
        self.activate(version)
        if not self.pin and self.channel == "staging" and self.registry:
            key = models.receipt_key(version, self.contract)
            proof, _ = self.registry.read_json(key)
            wanted = {"version": version, "contract": self.contract, "smoke": "passed"}
            if proof is None:
                self.registry.write_json(key, wanted)
            elif proof != wanted:
                raise ValueError("Staging receipt did not match the running detector")
            self.promote(release)

    def promote(self, release):
        prod_key = models.release_key("production")
        current, etag = self.registry.read_json(prod_key)
        if current == release:
            return
        if current and current["trained_on"] >= release["trained_on"]:
            if (current["trained_on"], current["version"]) != (
                release["trained_on"],
                release["version"],
            ):
                return
        newest, _ = self.registry.read_json(models.release_key("staging"))
        if newest == release:
            self.registry.write_json(prod_key, release, etag)


async def refresh_models(serving):
    while True:
        try:
            await asyncio.to_thread(serving.refresh)
        except Exception as exc:
            logger.warning("VietFood refresh deferred (%s)", type(exc).__name__)
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(app):
    key = os.environ["VISION_API_KEY"]
    if len(key) < 32 or not key.isascii():
        raise ValueError("Configure a VISION_API_KEY with at least 32 ASCII characters")
    channel = os.environ.get("YOLO_CHANNEL", "production")
    models.release_key(channel)
    registry = (
        models.Registry.from_environment()
        if os.environ.get("YOLO_REGISTRY_BUCKET")
        else None
    )
    pin = os.environ.get("YOLO_PIN_SHA")
    if pin and not registry and pin != models.bundled_version():
        raise ValueError("A non-bundled pin requires the model registry")
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    from ultralytics import settings

    settings.update({"sync": False, "runs_dir": tempfile.gettempdir()})
    serving = ServingModels(
        registry, channel, pin, os.environ.get("YOLO_DEVICE", "cpu")
    )
    app.state.serving = serving
    app.state.key = key
    app.state.capacity = asyncio.Lock()
    try:
        await asyncio.to_thread(serving.refresh)
    except Exception as exc:
        logger.warning("VietFood startup refresh deferred (%s)", type(exc).__name__)
    if serving.active is None and not pin:
        try:
            await asyncio.to_thread(serving.activate, models.bundled_version())
        except Exception as exc:
            logger.warning(
                "Bundled VietFood checkpoint could not load (%s)", type(exc).__name__
            )
    worker = asyncio.create_task(refresh_models(serving))
    try:
        yield
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health/ready")
def ready(request: Request):
    active = request.app.state.serving.active
    return JSONResponse(
        {"status": "ok", "version": active[0]} if active else {"status": "unavailable"},
        status_code=200 if active else 503,
    )


async def read_photo(request):
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_REQUEST_BYTES:
            raise HTTPException(413, "Image request exceeds the size limit")
        body.extend(chunk)
    try:
        images = json.loads(body)["images"]
        if not isinstance(images, list) or len(images) != 1:
            raise ValueError("Expected one image")
        photo = base64.b64decode(images[0]["base64"], validate=True)
        if not 0 < len(photo) <= MAX_IMAGE_BYTES:
            raise ValueError("Image exceeds the size limit")
        return photo
    except (ValueError, TypeError, KeyError, binascii.Error) as exc:
        raise HTTPException(422, "Expected one base64 image") from exc


@app.post("/predict")
async def predict(request: Request):
    state = request.app.state
    auth = request.headers.get("Authorization", "").encode()
    if not hmac.compare_digest(auth, f"Bearer {state.key}".encode()):
        raise HTTPException(401, "Invalid inference credential")
    if state.capacity.locked() or not state.serving.active:
        raise HTTPException(503, "Inference is busy or unavailable")
    async with state.capacity:
        _, model = state.serving.active
        photo = await read_photo(request)
        try:
            return await asyncio.to_thread(model.predict, photo)
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise HTTPException(422, "Image could not be decoded") from exc

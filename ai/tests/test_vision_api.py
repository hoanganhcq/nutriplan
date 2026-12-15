import base64
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from ai.vision_api.app import create_app

KEY = "test-only-not-a-secret-" + "x" * 43
HEADERS = {"Authorization": f"Bearer {KEY}"}


def payload(content=None, mime="image/png"):
    if content is None:
        stream = BytesIO()
        Image.new("RGB", (32, 32)).save(stream, "PNG")
        content = stream.getvalue()
    return {
        "images": [{"mimeType": mime, "base64": base64.b64encode(content).decode()}]
    }


class Model:
    def predict(self, content):
        return {
            "image": {"width": 32, "height": 32},
            "detections": [
                {
                    "label": "Pho",
                    "dataset_class_id": 0,
                    "confidence": 0.9,
                    "bbox_xyxy": [0, 8, 16, 24],
                    "portion": {"estimated_mass_g": 125},
                }
            ],
            "warnings": ["PORTION_UNVALIDATED"],
        }


@pytest.fixture
def factory(monkeypatch):
    monkeypatch.setenv("VISION_API_KEY", KEY)
    return create_app


def test_missing_key_fails_closed(monkeypatch):
    monkeypatch.delenv("VISION_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="VISION_API_KEY"):
        create_app()


def test_auth_endpoints_and_single_startup_load(factory):
    loads = []

    def load():
        loads.append(1)
        return Model()

    with TestClient(factory(load)) as client:
        for path in ["/health", "/ready"]:
            assert client.get(path).status_code == 401
            assert (
                client.get(path, headers={"Authorization": "Bearer wrong"}).status_code
                == 401
            )
            assert client.get(path, headers=HEADERS).status_code == 200
        assert client.post("/predict", json=payload()).status_code == 401
        for _ in range(2):
            result = client.post("/predict", json=payload(), headers=HEADERS)
            assert result.status_code == 200
            assert result.json()["detections"][0]["vietfoodClassId"] == 0
            assert result.json()["detections"][0]["bbox"] == [0, 0.25, 0.5, 0.75]
        assert loads == [1]
        for path in ["/docs", "/openapi.json", "/meals", "/redoc"]:
            assert client.get(path, headers=HEADERS).status_code == 404


def test_not_ready_and_inference_failure(factory):
    def fail():
        raise RuntimeError("private details")

    with TestClient(factory(fail)) as client:
        assert client.get("/health", headers=HEADERS).status_code == 200
        assert client.get("/ready", headers=HEADERS).status_code == 503
        assert (
            client.post("/predict", json=payload(), headers=HEADERS).status_code == 503
        )

    class Broken:
        def predict(self, _):
            raise RuntimeError("private details")

    with TestClient(factory(Broken)) as client:
        result = client.post("/predict", json=payload(), headers=HEADERS)
        assert result.status_code == 503
        assert "private" not in result.text


def test_image_validation_and_limits(factory):
    with TestClient(factory(Model)) as client:
        for body, status in [
            ({}, 422),
            ({"images": []}, 422),
            ({"images": [1, 2]}, 422),
            (payload(b"not image"), 422),
            (payload(mime="image/jpeg"), 422),
            ({"images": [{"mimeType": "image/png", "base64": "!!!"}]}, 422),
            (payload(b"x" * (3 * 1024 * 1024 + 1)), 413),
        ]:
            assert (
                client.post("/predict", json=body, headers=HEADERS).status_code
                == status
            )
        assert (
            client.post(
                "/predict",
                content=b"x" * (5 * 1024 * 1024),
                headers=HEADERS | {"Content-Type": "application/json"},
            ).status_code
            == 413
        )
        assert (
            client.post("/predict", content="bad", headers=HEADERS).status_code == 415
        )
        stream = BytesIO()
        Image.new("RGB", (4001, 4000)).save(stream, "PNG")
        assert (
            client.post(
                "/predict", json=payload(stream.getvalue()), headers=HEADERS
            ).status_code
            == 413
        )


def test_busy_rejected_but_health_works_and_slot_recovers(factory):
    entered, release = threading.Event(), threading.Event()

    class Slow:
        def predict(self, _):
            entered.set()
            assert release.wait(5)
            return {"detections": [], "warnings": []}

    with TestClient(factory(Slow)) as client, ThreadPoolExecutor(1) as pool:
        first = pool.submit(client.post, "/predict", json=payload(), headers=HEADERS)
        try:
            assert entered.wait(3)
            assert (
                client.post("/predict", json=payload(), headers=HEADERS).status_code
                == 429
            )
            assert client.get("/ready", headers=HEADERS).status_code == 200
        finally:
            release.set()
        assert first.result().status_code == 200
        assert (
            client.post("/predict", json=payload(), headers=HEADERS).status_code == 200
        )


@pytest.mark.skipif(
    os.getenv("RUN_VISION_REAL") != "1", reason="opt-in real checkpoint inference"
)
def test_real_checkpoint(factory):
    root = Path(__file__).resolve().parents[2]
    image = root / "data/FE_images/an-gi-94-16715878747321412948503.jpg"
    with TestClient(factory()) as client:
        assert client.get("/ready", headers=HEADERS).status_code == 200
        response = client.post(
            "/predict", json=payload(image.read_bytes(), "image/jpeg"), headers=HEADERS
        )
        assert response.status_code == 200, response.text
        assert "PORTION_UNVALIDATED" in response.json()["warnings"]
        print("REAL_CHECKPOINT_RESULT", response.json())

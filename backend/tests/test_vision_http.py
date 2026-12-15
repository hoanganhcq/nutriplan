"""Isolated HTTP contract and meal flow; no production or MySQL writes."""

import json
import os
import subprocess
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from unittest.mock import ANY, Mock

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import settings
from app.core.exceptions import AppException
from app.services import health_service, meal_service, vietfood, vision_service


@contextmanager
def provider_server(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize(
    "real_model",
    [
        False,
        pytest.param(
            True,
            marks=pytest.mark.skipif(
                os.getenv("RUN_VISION_REAL") != "1", reason="opt-in real model E2E"
            ),
        ),
    ],
)
def test_real_http_bridge_preserves_unconfirmed_kb_candidates(
    monkeypatch, tmp_path, real_model
):
    # CI runs pytest from backend/, while the standalone AI package lives at root.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    from ai.vision_api.app import create_app

    # Fixture output uses a real KB class and its own model label, not guessed names.
    _, kb, _, _ = vietfood._catalog()
    entry = next(
        e
        for e in kb["mapping"]["entries"]
        if e["supported_output"] and e["candidate_food_ids"]
    )

    class Model:
        def predict(self, _):
            return {
                "image": {"width": 64, "height": 64},
                "detections": [
                    {
                        "label": entry["model_label"],
                        "dataset_class_id": entry["dataset_class_id"],
                        "confidence": 0.91,
                        "bbox_xyxy": [8, 16, 24, 48],
                        "portion": {"estimated_mass_g": 123},
                    }
                ],
                "warnings": ["PORTION_UNVALIDATED"],
            }

    key = "synthetic-unit-key-" + "x" * 43
    monkeypatch.setenv("VISION_API_KEY", key)
    with TestClient(create_app(None if real_model else Model)) as vision:

        class Bridge(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.respond(
                    vision.get(
                        self.path,
                        headers={
                            "Authorization": self.headers.get("Authorization", "")
                        },
                    )
                )

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                self.respond(
                    vision.post(
                        self.path,
                        content=body,
                        headers={
                            "Authorization": self.headers.get("Authorization", ""),
                            "Content-Type": "application/json",
                        },
                    )
                )

            def respond(self, response):
                self.send_response(response.status_code)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(response.content)

        with provider_server(Bridge) as origin:
            monkeypatch.setattr(settings, "vision_provider", "http")
            monkeypatch.setattr(settings, "vision_url", origin + "/predict")
            monkeypatch.setattr(settings, "vision_health_url", origin + "/ready")
            monkeypatch.setattr(settings, "vision_api_key", key)
            assert health_service.vision_status() == "ok"
            stream = BytesIO()
            Image.new("RGB", (64, 64)).save(stream, "PNG")
            mime = "image/png"
            if real_model:
                root = Path(__file__).resolve().parents[2]
                content = (
                    root / "data/FE_images/an-gi-94-16715878747321412948503.jpg"
                ).read_bytes()
                mime = "image/jpeg"
            else:
                content = stream.getvalue()
            image_path = tmp_path / "meal-image"
            image_path.write_bytes(content)
            monkeypatch.setattr(meal_service.consent_service, "get", lambda *_: {})
            require = Mock()
            monkeypatch.setattr(meal_service.consent_service, "require", require)
            monkeypatch.setattr(
                meal_service.meal_repository, "create", lambda *_, **__: 42
            )
            added = Mock()
            monkeypatch.setattr(meal_service.meal_repository, "add_item", added)
            detail = {
                "mealId": 42,
                "householdId": 1,
                "mealType": "lunch",
                "eatenAt": "2026-12-08T12:00:00",
                "status": "draft",
                "revision": 1,
                "items": [],
                "confidence": None,
                "memberIds": [],
                "isEstimate": True,
                "warnings": ["PORTION_UNVALIDATED"],
                "totals": {"kcal": 0, "proteinG": 0, "carbG": 0, "fatG": 0},
                "knownTotals": {
                    "kcal": None,
                    "proteinG": None,
                    "carbG": None,
                    "fatG": None,
                },
                "missingNutrients": [],
            }

            def save_recognition(_db, _meal_id, encoded):
                detail["recognition"] = json.loads(encoded)

            monkeypatch.setattr(
                meal_service.meal_repository, "set_recognition", save_recognition
            )
            monkeypatch.setattr(meal_service, "detail", lambda *_: detail)
            monkeypatch.setattr(
                vietfood,
                "_import_food",
                lambda _db, food, _sources, **_: 100 + len(food["food_id"]),
            )
            result = meal_service.analyze(
                Mock(),
                1,
                1,
                [(mime, content)],
                "lunch",
                None,
                [],
                True,
            )
            require.assert_called_with(ANY, 1, 1, "send_image_to_ai_provider")
            assert result["items"] == []
            assert result["recognition"][0]["grams"] > 0
            assert result["recognition"][0]["regions"]
            if not real_model:
                assert result["recognition"][0]["grams"] == 123
                assert result["recognition"][0]["dishes"]
                assert result["recognition"][0]["regions"] == [
                    {"imageIndex": 0, "bbox": [0.125, 0.25, 0.375, 0.75]}
                ]
            added.assert_not_called()
            # Full isolated multipart transport through the actual Node proxy,
            # Backend router, HTTP provider, local Vision API, and KB mapping.
            from app.dependencies import get_current_session, get_db
            from app.main import app

            monkeypatch.setitem(app.dependency_overrides, get_db, lambda: Mock())
            monkeypatch.setitem(
                app.dependency_overrides, get_current_session, lambda: {"session_id": 1}
            )
            with TestClient(app) as backend:

                class BackendBridge(BaseHTTPRequestHandler):
                    def log_message(self, *_):
                        pass

                    def do_POST(self):
                        raw = self.rfile.read(int(self.headers["Content-Length"]))
                        response = backend.post(
                            self.path,
                            content=raw,
                            headers={
                                "Authorization": self.headers.get("Authorization", ""),
                                "Content-Type": self.headers["Content-Type"],
                            },
                        )
                        self.send_response(response.status_code)
                        self.send_header("Content-Type", "application/json")
                        self.end_headers()
                        self.wfile.write(response.content)

                with provider_server(BackendBridge) as backend_origin:
                    root = Path(__file__).resolve().parents[2]
                    completed = subprocess.run(
                        [
                            "node",
                            str(
                                root / "frontend/tests/fixtures/vision-proxy-client.mjs"
                            ),
                        ],
                        cwd=root,
                        env=os.environ
                        | {
                            "TEST_VISION_BACKEND": backend_origin,
                            "TEST_VISION_IMAGE_PATH": str(image_path),
                            "TEST_VISION_MIME": mime,
                            "TEST_EXPECTED_RECOGNITION": json.dumps(
                                result["recognition"]
                            ),
                        },
                        capture_output=True,
                        text=True,
                        timeout=15,
                    )
                    assert completed.returncode == 0, (
                        completed.stdout + completed.stderr
                    )
                    assert "LOCAL_PROXY_BACKEND_VISION_E2E_OK" in completed.stdout
            monkeypatch.setattr(settings, "vision_api_key", "wrong")
            assert health_service.vision_status() == "down"
            with pytest.raises(AppException, match="Vision provider failed"):
                vision_service.recognize([("image/png", stream.getvalue())])
    # PC/tunnel offline: bounded failure, never a model label fabricated by API.
    assert health_service.vision_status() == "down"
    with pytest.raises(AppException) as failed:
        vision_service.recognize([("image/png", b"image")])
    assert failed.value.code == "VISION_UNAVAILABLE"


@pytest.mark.parametrize(
    "body",
    [
        {"detections": [None]},
        {"detections": [{"name": "dish", "grams": "bad"}]},
        {"detections": [{"name": "dish", "confidence": float("nan")}]},
        {"detections": [{"name": "dish", "vietfoodClassId": True}]},
        {"detections": [{"name": "dish", "bbox": [0, 0, 1.2, 1]}]},
        {"detections": [{"name": "dish", "bbox": [0, 0, 1, 1], "imageIndex": 1}]},
        {"detections": [], "warnings": "bad"},
    ],
)
def test_invalid_provider_responses_are_controlled(monkeypatch, body):
    monkeypatch.setattr(settings, "vision_provider", "http")
    monkeypatch.setattr(settings, "vision_url", "https://provider.invalid/predict")

    @contextmanager
    def response(*_, **__):
        yield BytesIO(json.dumps(body).encode())

    monkeypatch.setattr(vision_service, "urlopen", response)
    with pytest.raises(AppException) as failed:
        vision_service.recognize([("image/png", b"img")])
    assert failed.value.status_code == 502


def test_timeout_and_consent_do_not_create_a_meal(monkeypatch):
    monkeypatch.setattr(settings, "vision_provider", "http")
    monkeypatch.setattr(settings, "vision_url", "https://provider.invalid/predict")
    monkeypatch.setattr(meal_service.consent_service, "get", lambda *_: {})
    monkeypatch.setattr(meal_service.consent_service, "require", lambda *_: None)
    create = Mock()
    monkeypatch.setattr(meal_service.meal_repository, "create", create)

    def timeout(*_, **__):
        raise TimeoutError()

    monkeypatch.setattr(vision_service, "urlopen", timeout)
    for external in [False, True]:
        with pytest.raises(AppException) as failed:
            meal_service.analyze(
                Mock(), 1, 1, [("image/png", b"img")], "lunch", None, [], external
            )
        assert failed.value.code == "VISION_UNAVAILABLE"
    create.assert_not_called()


@pytest.mark.skipif(os.getenv("RUN_VISION_REAL") != "1", reason="opt-in real model E2E")
def test_remote_permission_failure_uses_real_local_vietfood(monkeypatch, caplog):
    class Denied(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_error(403)

        def log_message(self, *_):
            pass

    assert vietfood.initialize()
    monkeypatch.setattr(settings, "vision_provider", "http")
    monkeypatch.setattr(settings, "vision_http_fallback_local", True)
    monkeypatch.setattr(meal_service.consent_service, "get", lambda *_: {})
    require = Mock()
    monkeypatch.setattr(meal_service.consent_service, "require", require)
    monkeypatch.setattr(meal_service.meal_repository, "create", lambda *_, **__: 42)
    saved = Mock()
    monkeypatch.setattr(meal_service.meal_repository, "set_recognition", saved)
    added = Mock()
    monkeypatch.setattr(meal_service.meal_repository, "add_item", added)
    monkeypatch.setattr(meal_service, "detail", lambda *_: {})
    monkeypatch.setattr(
        vietfood,
        "_import_food",
        lambda _db, food, _sources, **_: 100 + len(food["food_id"]),
    )
    photo = (
        Path(__file__).resolve().parents[2]
        / "data/FE_images/an-gi-94-16715878747321412948503.jpg"
    ).read_bytes()
    with provider_server(Denied) as origin, caplog.at_level("INFO"):
        monkeypatch.setattr(settings, "vision_url", origin + "/predict")
        meal_service.analyze(
            Mock(), 1, 1, [("image/jpeg", photo)], "lunch", None, [], True
        )
    require.assert_called_once_with(ANY, 1, 1, "send_image_to_ai_provider")
    suggestions = json.loads(saved.call_args.args[2])
    assert suggestions and all(
        item["provider"] == "vietfood_local" for item in suggestions
    )
    assert "fallback_reason=http_403" in caplog.text
    added.assert_not_called()


def test_redirect_is_not_followed_with_key(monkeypatch):
    calls = []

    class Redirect(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            calls.append(self.path)
            self.send_response(302)
            self.send_header("Location", "/credential-leak")
            self.end_headers()

    with provider_server(Redirect) as origin:
        monkeypatch.setattr(settings, "vision_provider", "http")
        monkeypatch.setattr(settings, "vision_url", origin + "/predict")
        monkeypatch.setattr(settings, "vision_health_url", origin + "/ready")
        assert health_service.vision_status() == "down"
        assert calls == ["/ready"]

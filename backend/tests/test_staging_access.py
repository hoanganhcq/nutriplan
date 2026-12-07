"""Staging boundary tests: no database connection or production credentials."""

import asyncio

import pytest
from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.staging_access import StagingAccessMiddleware

TOKEN = "ci-only-staging-access-token-not-a-production-secret"
HEADER = "X-NutriPlan-Staging-Token"


def gated_app(enabled=True):
    application = FastAPI()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["https://tester.example.invalid"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(
        StagingAccessMiddleware, enabled=enabled, token=TOKEN if enabled else None
    )

    @application.get("/protected")
    def protected(request: Request):
        return {
            "authorization": request.headers.get("authorization"),
            "gateway_header_forwarded": HEADER.lower() in request.headers,
        }

    @application.get("/health/live")
    def live():
        return {"status": "ok"}

    @application.get("/health/ready", status_code=503)
    def ready():
        return {"status": "unavailable"}

    @application.websocket("/ws")
    async def websocket(socket: WebSocket):
        await socket.accept()
        await socket.send_text("protected")
        await socket.close()

    return application


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/sessions"),
        ("GET", "/protected"),
        ("GET", "/openapi.json"),
        ("GET", "/health"),
        ("GET", "/health/live/extra"),
        ("POST", "/health/live"),
        ("HEAD", "/health/ready"),
        ("OPTIONS", "/sessions"),
    ],
)
def test_no_business_or_method_bypass_without_gateway_token(method, path):
    with TestClient(gated_app()) as client:
        response = client.request(method, path)
        assert response.status_code == 403
        assert response.headers["cache-control"] == "no-store"
        assert TOKEN not in response.text


def test_only_exact_get_health_probes_bypass_and_readiness_remains_honest():
    with TestClient(gated_app()) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 503


def test_valid_gateway_token_preserves_session_bearer_and_is_not_forwarded():
    with TestClient(gated_app()) as client:
        response = client.get(
            "/protected",
            headers={HEADER: TOKEN, "Authorization": "Bearer separate-session"},
        )
        assert response.status_code == 200
        assert response.json() == {
            "authorization": "Bearer separate-session",
            "gateway_header_forwarded": False,
        }
        assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "headers",
    [
        {HEADER: "incorrect"},
        {"Authorization": "Bearer " + TOKEN},
        [(HEADER, TOKEN), (HEADER, TOKEN)],
        [(HEADER, TOKEN), (HEADER, "incorrect")],
    ],
)
def test_wrong_token_slot_and_duplicate_headers_fail_closed(headers):
    with TestClient(gated_app()) as client:
        assert client.get("/protected", headers=headers).status_code == 403


def test_query_and_preflight_do_not_authenticate():
    with TestClient(gated_app()) as client:
        assert client.get("/protected", params={"token": TOKEN}).status_code == 403
        response = client.options(
            "/protected",
            headers={
                "Origin": "https://tester.example.invalid",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert response.status_code == 403
        assert "access-control-allow-origin" not in response.headers


def test_disabled_gate_keeps_existing_api_behavior():
    with TestClient(gated_app(enabled=False)) as client:
        assert client.get("/protected").status_code == 200


def test_unauthorized_upload_is_rejected_before_receiving_any_body():
    statuses = []

    async def receive():
        raise AssertionError("Unauthorized request body must not be read")

    async def send(message):
        if message["type"] == "http.response.start":
            statuses.append(message["status"])

    async def downstream(scope, receive, send):
        raise AssertionError("Unauthorized request reached application")

    asyncio.run(
        StagingAccessMiddleware(downstream, enabled=True, token=TOKEN)(
            {"type": "http", "method": "POST", "path": "/meals/analyze", "headers": []},
            receive,
            send,
        )
    )
    assert statuses == [403]


def test_websocket_does_not_bypass_gate():
    from starlette.websockets import WebSocketDisconnect

    with TestClient(gated_app()) as client:
        with pytest.raises(WebSocketDisconnect) as error:
            with client.websocket_connect("/ws"):
                pass
        assert error.value.code == 1008
        with client.websocket_connect("/ws", headers={HEADER: TOKEN}) as socket:
            assert socket.receive_text() == "protected"


@pytest.mark.parametrize(
    "options",
    [
        {"staging_access_enabled": True},
        {"staging_access_enabled": True, "staging_access_token": "short"},
        {"staging_access_enabled": True, "staging_access_token": " " * 50},
        {"staging_access_token": TOKEN},
    ],
)
def test_incomplete_or_weak_staging_configuration_fails_at_startup(options):
    with pytest.raises(ValidationError) as error:
        Settings(
            _env_file=None, database_url="mysql://unused@localhost/nutriplan", **options
        )
    assert TOKEN not in str(error.value)


def test_valid_secret_is_redacted_in_settings():
    config = Settings(
        _env_file=None,
        database_url="mysql://unused@localhost/nutriplan",
        staging_access_enabled=True,
        staging_access_token=TOKEN,
    )
    assert config.staging_access_token.get_secret_value() == TOKEN
    assert TOKEN not in repr(config)

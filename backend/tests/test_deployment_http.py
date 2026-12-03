import asyncio

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app.core.request_limits import RequestLimitMiddleware
from app.main import app
from app.services import health_service


def test_liveness_and_readiness_report_database_failure_without_exposing_details(
    monkeypatch,
):
    monkeypatch.setattr(health_service, "database_ready", lambda: False)
    with TestClient(app) as client:
        assert client.get("/health/live").json() == {"status": "ok"}
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "unavailable"}
        monkeypatch.setattr(health_service, "database_ready", lambda: True)
        assert client.get("/health/ready").status_code == 200


@pytest.mark.parametrize("with_length", [True, False])
def test_body_limit_covers_declared_and_streamed_bodies(with_length):
    limited_app = FastAPI()
    limited_app.add_middleware(RequestLimitMiddleware, max_bytes=10)

    @limited_app.post("/")
    async def consume(request: Request):
        await request.body()
        return {"ok": True}

    with TestClient(limited_app) as client:
        body = b"x" * 11 if with_length else iter([b"x" * 6, b"y" * 5])
        assert client.post("/", content=body).status_code == 413
        assert client.post("/", content=b"ok").status_code == 200


def test_body_limit_counts_multiple_asgi_frames():
    statuses = []
    frames = iter(
        [
            {"type": "http.request", "body": b"123456", "more_body": True},
            {"type": "http.request", "body": b"78901", "more_body": False},
        ]
    )

    async def receive():
        return next(frames)

    async def send(message):
        if message["type"] == "http.response.start":
            statuses.append(message["status"])

    limited_app = FastAPI()
    limited_app.add_middleware(RequestLimitMiddleware, max_bytes=10)

    @limited_app.post("/")
    async def consume(request: Request):
        await request.body()
        return {}

    asyncio.run(
        limited_app(
            {
                "type": "http",
                "method": "POST",
                "path": "/",
                "query_string": b"",
                "headers": [],
            },
            receive,
            send,
        )
    )
    assert statuses == [413]

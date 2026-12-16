"""Private views and API for the backend QA console."""

import asyncio
import base64
import binascii
import hmac
import json
from dataclasses import asdict
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, JSONResponse, StreamingResponse

from app.core.config import settings
from app.core.exceptions import AppException
from app.testing import evaluation, evidence
from app.testing.execution import blocked_diagnostic, blocked_reason
from app.testing.registry import FLOWS, GATES, GROUPS, NODES, TARGETS, describe
from app.testing.runner import RunBusy, node_history, overall_status

HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}
PAGE_HEADERS = HEADERS | {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; "
    "base-uri 'none'; form-action 'none'",
    "Referrer-Policy": "no-referrer",
}
STATIC = Path(__file__).resolve().parents[1] / "testing/static"
ASSETS = {"console.js": "text/javascript", "console.css": "text/css"}


class QAAuthenticationRequired(Exception):
    pass


def challenge(_request, _exception):
    return JSONResponse(
        {"error": {"code": "TESTING_AUTH_REQUIRED", "message": "Cần quyền QA."}},
        status_code=401,
        headers=HEADERS
        | {"WWW-Authenticate": 'Basic realm="NutriPlan QA", charset="UTF-8"'},
    )


def _authorized(header, token):
    if len(header) > 1024 or " " not in header:
        return False
    scheme, value = header.split(" ", 1)
    if scheme.lower() == "basic":
        try:
            supplied = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError):
            return False
        return hmac.compare_digest(supplied, b"qa:" + token)
    return scheme.lower() == "bearer" and hmac.compare_digest(value.encode(), token)


def authorize(request: Request):
    if request.headers.get("sec-fetch-site") not in (
        None,
        "same-origin",
        "none",
    ) or request.headers.get("origin") not in (None, str(request.base_url).rstrip("/")):
        raise AppException(
            "TESTING_ORIGIN_DENIED", "Yêu cầu phải cùng nguồn với console.", 403
        )
    if settings.testing_console_auth_required:
        token = settings.testing_console_token
        credentials = request.headers.getlist("authorization")
        if (
            token is None
            or len(credentials) != 1
            or not _authorized(credentials[0], token.get_secret_value().encode("ascii"))
        ):
            raise QAAuthenticationRequired
    if request.method == "POST" and request.headers.get("x-nutriplan-testing") != "1":
        raise AppException("TESTING_REQUEST_DENIED", "Thiếu xác nhận yêu cầu QA.", 403)


class TestingRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def private_route(request: Request):
            authorize(request)
            response = await handler(request)
            response.headers.update(HEADERS)
            return response

        return private_route


router = APIRouter(
    prefix="/internal/testing", route_class=TestingRoute, include_in_schema=False
)


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str = Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")


def _runner(request):
    return request.app.state.testing_runner


def _get_run(runner, run_id):
    entry = runner.get(run_id)
    if entry is None:
        raise AppException("TEST_RUN_NOT_FOUND", "Không tìm thấy lượt kiểm thử.", 404)
    return entry


@router.get("/ui")
def console():
    return FileResponse(
        STATIC / "index.html", headers=PAGE_HEADERS, media_type="text/html"
    )


@router.get("/assets/{asset}")
def asset_file(asset: str):
    if asset not in ASSETS:
        raise AppException("NOT_FOUND", "Không tìm thấy tài nguyên.", 404)
    return FileResponse(STATIC / asset, headers=HEADERS, media_type=ASSETS[asset])


@router.get("/registry")
def registry(request: Request):
    runner = _runner(request)
    runs = runner.recent()
    nodes = {}
    for key, node in NODES.items():
        history = node_history(runs, key)
        blocker = blocked_diagnostic(node)
        latest = (
            {"status": "blocked"} | blocker
            if blocker
            else history[0]
            if history
            else {"status": "not_run"}
        )
        nodes[key] = describe(node) | {
            "latest": latest,
            "blocked_reason": blocker["reason"] if blocker else None,
        }
    return {
        "groups": [
            asdict(group)
            | {
                "status": overall_status(nodes[node]["latest"] for node in group.nodes),
                "port": request.url.port if group.port else None,
            }
            for group in GROUPS
        ],
        "flows": [asdict(flow) for flow in FLOWS],
        "nodes": nodes,
        "active_run_id": next(
            (row["run_id"] for row in runs if row["status"] == "running"), None
        ),
    }


@router.post("/run", status_code=202)
def start_run(request: Request, payload: RunRequest):
    if payload.target not in TARGETS:
        raise AppException(
            "TEST_TARGET_NOT_FOUND", "Mục kiểm thử chưa có trong registry.", 404
        )
    try:
        return {"run_id": _runner(request).start(payload.target)}
    except RunBusy:
        raise AppException(
            "TEST_RUN_BUSY", "Một lượt kiểm thử đang chạy.", 409
        ) from None


@router.get("/runs/{run_id}")
def read_run(request: Request, run_id: str):
    return _get_run(_runner(request), run_id)


@router.post("/runs/{run_id}/cancel", status_code=202)
def cancel_run(request: Request, run_id: str):
    runner = _runner(request)
    _get_run(runner, run_id)
    if not runner.cancel(run_id):
        raise AppException("TEST_RUN_FINISHED", "Lượt kiểm thử đã kết thúc.", 409)
    return {"run_id": run_id, "cancel_requested": True}


@router.get("/runs/{run_id}/stream")
async def stream_run(request: Request, run_id: str):
    runner = _runner(request)
    initial = await run_in_threadpool(_get_run, runner, run_id)

    async def stream():
        snapshot = initial
        previous = None
        while snapshot and not await request.is_disconnected():
            current = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
            if current != previous:
                yield f"event: run\ndata: {current}\n\n"
                previous = current
            else:
                yield ": waiting\n\n"
            if snapshot["status"] != "running":
                break
            await asyncio.sleep(1)
            snapshot = await run_in_threadpool(runner.get, run_id)

    return StreamingResponse(stream(), media_type="text/event-stream", headers=HEADERS)


@router.get("/history")
def history(request: Request, node_id: str | None = None):
    runs = _runner(request).recent()
    if node_id:
        if node_id not in NODES:
            raise AppException(
                "TEST_TARGET_NOT_FOUND", "Không tìm thấy ô kiểm thử.", 404
            )
        return node_history(runs, node_id)
    return [
        {
            key: row[key]
            for key in ("run_id", "target", "status", "started_at", "finished_at")
        }
        for row in runs
    ]


@router.get("/gate")
def read_gate(request: Request):
    return evidence.release_gate(
        _runner(request).recent(),
        {key: blocked_reason(NODES[key]) for _, _, nodes in GATES for key in nodes},
    )


@router.get("/evaluation")
async def read_evaluation():
    return await run_in_threadpool(evaluation.load_evaluation_payload)


@router.post("/evaluation/recompute")
async def recompute_evaluation():
    return await run_in_threadpool(evaluation.recompute_summary)

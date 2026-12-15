import base64
import json
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic, sleep

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.core.config import Settings, settings
from app.core.exceptions import AppException
from app.main import app, app_exception_handler
from app.routers import testing
from app.services import llm_providers
from app.testing import execution, registry, runner

TOKEN = "qa-test-only-not-a-real-secret-ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def test_registry_resolves_only_trusted_targets():
    assert len(registry.NODES) == len(registry._NODES)
    assert all(
        set(items) <= registry.NODES.keys() for items in registry.TARGETS.values()
    )
    assert len(registry.GATES) == 6
    assert {
        "proxy_security",
        "mysql_migration",
        "llm_guardrails",
        "allergen_leakage",
    } <= set(registry.TARGETS["release-gate"])
    smoke = registry.NODES["llm_live_smoke"]
    assert smoke.requires == ("api_key",)
    assert {target for target, ids in registry.TARGETS.items() if smoke.id in ids} == {
        smoke.id,
        "rag_llm",
    }
    assert registry.ROOT.joinpath(registry.NODES["kb_validate"].file_path).is_file()
    assert not any(node.destructive for node in registry.NODES.values())


def test_commands_keep_production_env_and_shell_out(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "mysql://unsuitable.example/database")
    monkeypatch.setenv("VISION_API_KEY", "never-in-the-child-environment")
    monkeypatch.setenv("GROQ_API_KEY", "credential-must-remain-in-backend")
    monkeypatch.setenv("LIVE_NUTRIPLAN_UI_URL", "https://unsuitable.example")
    monkeypatch.setenv("TESTING_CONSOLE_TOKEN", TOKEN)
    command, env, report = execution.command_for(
        registry.NODES["api_contracts"], tmp_path
    )
    assert command[1:3] == ["-m", "pytest"]
    assert "not integration and not mysql_support" in command
    assert env["DATABASE_URL"].startswith("disabled://")
    assert (
        not {"VISION_API_KEY", "TESTING_CONSOLE_TOKEN", "LIVE_NUTRIPLAN_UI_URL"}
        & env.keys()
    )
    assert report.parent == tmp_path
    command, _, _ = execution.command_for(registry.NODES["meal_flow_api"], tmp_path)
    assert Path(command[1]).name == "test_isolated_mysql.py"
    assert "tests" in Path(command[3]).parts
    live, live_env, live_report = execution.command_for(
        registry.NODES["e2e_live"], tmp_path
    )
    assert Path(live[1]).name == "test_isolated_mysql.py"
    assert live[2:] == ["--browser-e2e", "--junitxml", str(live_report)]
    assert live_env["DATABASE_URL"].startswith("disabled://")
    assert not {"LIVE_NUTRIPLAN_UI_URL", "GROQ_API_KEY"} & live_env.keys()
    linux, linux_env, _ = execution.command_for(registry.NODES["linux_image"], tmp_path)
    assert Path(linux[1]).name == "test_isolated_linux_image.py"
    assert linux[2:] == ["--run-id", tmp_path.name]
    assert linux_env["DATABASE_URL"].startswith("disabled://")


def test_junit_reports_only_case_metadata(tmp_path):
    report = tmp_path / "report.xml"
    report.write_text(
        """<testsuite>
        <testcase name="test_private[person@example.test]" time="0.1">
          <failure>password=not-public test_service.py:88</failure>
        </testcase>
        <testcase name="test_skipped">
          <skipped message="opt-in real model E2E"/>
        </testcase>
        <testcase name="test_success" time="0.22"/>
    </testsuite>""",
        encoding="utf-8",
    )
    counts, results = execution.read_junit(report)
    assert counts == {"passed": 1, "failed": 1, "skipped": 1}
    assert results[0]["name"] == "test_private"
    assert results[0]["locations"] == ["test_service.py:88"]
    assert results[1]["cause"] == "L2"
    assert "checkpoint" in results[1]["action"]
    assert "not-public" not in json.dumps(results)
    assert "person@example.test" not in json.dumps(results)


def test_console_disabled_by_default_and_weak_token_is_rejected():
    options = {"database_url": "disabled://qa@localhost/nutriplan", "_env_file": None}
    assert not Settings(**options).testing_console_enabled
    with pytest.raises(ValidationError):
        Settings(**options, testing_console_enabled=True, testing_console_token="short")
    if not settings.testing_console_enabled:
        with TestClient(app) as client:
            for path in ("/ui", "/assets/console.js", "/registry", "/gate"):
                assert client.get("/internal/testing" + path).status_code == 404


@pytest.fixture
def console(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "testing_console_token", SecretStr(TOKEN))
    qa_runner = runner.TestingRunner(tmp_path)

    @asynccontextmanager
    async def lifespan(_app):
        yield
        qa_runner.close()

    test_app = FastAPI(lifespan=lifespan)
    test_app.state.testing_runner = qa_runner
    test_app.add_exception_handler(AppException, app_exception_handler)
    test_app.add_exception_handler(testing.QAAuthenticationRequired, testing.challenge)
    test_app.include_router(testing.router)
    with TestClient(test_app, base_url="http://qa.test/internal/testing/") as client:
        yield client


def test_console_requires_qa_and_only_accepts_same_origin_writes(console):
    assert console.get("ui").status_code == 401
    assert console.get("assets/console.js").status_code == 401
    assert (
        console.post(
            "run", content="{", headers={"Content-Type": "application/json"}
        ).status_code
        == 401
    )
    assert "Basic" in console.get("ui").headers["www-authenticate"]
    assert (
        console.get(
            "registry", headers={"Authorization": "Bearer household"}
        ).status_code
        == 401
    )
    basic = base64.b64encode(f"qa:{TOKEN}".encode()).decode()
    ui = console.get("ui", headers={"Authorization": f"Basic {basic}"})
    assert ui.status_code == 200
    assert "Kiểm thử hệ thống" in ui.text
    assert ui.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in ui.headers["content-security-policy"]
    auth = {"Authorization": f"Bearer {TOKEN}"}
    assert (
        console.post(
            "run", headers=auth, json={"target": "vietfood_schema"}
        ).status_code
        == 403
    )
    auth["X-NutriPlan-Testing"] = "1"
    assert (
        console.post(
            "run",
            headers=auth | {"Origin": "http://other.test"},
            json={"target": "vietfood_schema"},
        ).status_code
        == 403
    )
    assert (
        console.post("run", headers=auth, json={"target": "unknown"}).status_code == 404
    )
    assert (
        console.post(
            "run", headers=auth, json={"target": "all", "shell": "test"}
        ).status_code
        == 422
    )
    inventory = console.get("registry", headers=auth).json()
    assert len(inventory["groups"]) == 6
    assert "token" not in inventory
    gates = console.get("gate", headers=auth).json()
    assert not gates["passed"]
    assert len(gates["stages"]) == 6


def test_single_run_can_be_cancelled_and_read_from_history(console, monkeypatch):
    entered = threading.Event()

    def run_until_cancelled(_node, cancelled):
        entered.set()
        while not cancelled():
            sleep(0.01)
        return {"status": "skipped", "reason": "Lượt chạy đã được hủy."}

    monkeypatch.setattr(runner, "execute", run_until_cancelled)
    auth = {"Authorization": f"Bearer {TOKEN}", "X-NutriPlan-Testing": "1"}
    response = console.post("run", headers=auth, json={"target": "vietfood_schema"})
    assert response.status_code == 202
    run_id = response.json()["run_id"]
    assert entered.wait(3)
    assert console.post("run", headers=auth, json={"target": "all"}).status_code == 409
    assert console.post(f"runs/{run_id}/cancel", headers=auth).status_code == 202
    deadline = monotonic() + 5
    while monotonic() < deadline:
        report = console.get(f"runs/{run_id}", headers=auth).json()
        if report["status"] != "running":
            break
        sleep(0.03)
    assert report["status"] == "cancelled"
    assert (
        console.get("history?node_id=vietfood_schema", headers=auth).json()[0]["run_id"]
        == run_id
    )
    stream = console.get(f"runs/{run_id}/stream", headers=auth)
    assert stream.status_code == 200
    assert "event: run" in stream.text and '"status":"cancelled"' in stream.text


def test_removed_console_route_keeps_ordinary_history(console):
    auth = {"Authorization": f"Bearer {TOKEN}", "X-NutriPlan-Testing": "1"}
    assert console.get("benchmarks/A/latest", headers=auth).status_code == 404
    assert (
        console.post("run", headers=auth, json={"target": "benchmark-A"}).status_code
        == 404
    )
    inventory = console.get("registry", headers=auth).json()
    assert "benchmarks" not in inventory
    assert "visual_review_gold" not in inventory["nodes"]
    with console.app.state.testing_runner._db() as db:
        record = {
            "run_id": "mixed",
            "target": "release-gate",
            "status": "failed",
            "started_at": 1,
            "finished_at": 2,
            "results": {
                "ruff_backend": {"status": "passed"},
                "benchmark-A": {"status": "failed"},
            },
            "log": [
                {"at": 1, "message": "Đã nhận lượt kiểm thử."},
                {"at": 2, "message": "A · Vision và khẩu phần · failed."},
            ],
        }
        for run_id, target in (("mixed", "release-gate"), ("retired", "benchmark-A")):
            data = json.dumps(record | {"run_id": run_id, "target": target})
            db.execute(
                "INSERT INTO runs (id, created_at, heartbeat, active, data) "
                "VALUES (?, 1, 2, 0, ?)",
                (run_id, data),
            )
    assert console.get("runs/retired", headers=auth).status_code == 404
    assert [item["run_id"] for item in console.get("history", headers=auth).json()] == [
        "mixed"
    ]
    mixed = console.get("runs/mixed", headers=auth).json()
    assert mixed["status"] == "passed"
    assert mixed["results"] == {"ruff_backend": {"status": "passed"}}
    assert len(mixed["log"]) == 1


def test_llm_smoke_requires_key_and_records_only_metadata(monkeypatch):
    smoke_node = registry.NODES["llm_live_smoke"]
    blocked = execution.execute(smoke_node, lambda: False)
    assert blocked["status"] == "blocked"
    assert "GROQ_API_KEY" in blocked["reason"]
    monkeypatch.setattr(llm_providers, "smoke_blocker", lambda: None)
    monkeypatch.setattr(
        llm_providers,
        "smoke",
        lambda: llm_providers.Completion(
            "synthetic content", "groq", "test-model", 180
        ),
    )
    result = execution.execute(smoke_node, lambda: False)
    assert result["status"] == "passed"
    assert result["llm"]["llm_provider"] == "groq"
    assert result["llm"]["latency_ms"] == 180
    assert "synthetic content" not in json.dumps(result)

"""Run the existing live Playwright suite against the caller's disposable MySQL."""

import json
import shutil
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from dotenv import dotenv_values

from app.testing.environment import loopback_port, process_environment
from app.testing.registry import ROOT

MISSING_GROQ_KEY = 80
API_START_FAILED = 81
CATALOG_IMPORT_FAILED = 82
FRONTEND_RUNNER = ROOT / "backend/app/testing/frontend_runner.mjs"


def _api_environment(backend, database_environment):
    config = dotenv_values(backend / ".env", interpolate=False)
    groq = {
        name: value
        for name in ("GROQ_API_KEY", "GROQ_MODEL", "GROQ_BASE_URL")
        if (value := config.get(name)) and value.strip()
    }
    if "GROQ_API_KEY" not in groq:
        return None
    return (
        process_environment()
        | {
            "PYTHONPATH": database_environment["PYTHONPATH"],
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "ENVIRONMENT": "test",
            "DATABASE_URL": database_environment["DATABASE_URL"],
            "TESTING_CONSOLE_ENABLED": "false",
            "CONTINUOUS_LEARNING_ENABLED": "false",
            "VISION_PROVIDER": "vietfood",
            "LLM_PROVIDER_ORDER": "groq",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        }
        | groq
    )


def _ready(server, origin):
    deadline = time.monotonic() + 45
    opener = build_opener(ProxyHandler({}))
    while server.poll() is None and time.monotonic() < deadline:
        try:
            with opener.open(f"{origin}/health", timeout=2) as response:
                services = json.load(response)["services"]
                if services["db"] == "ok" and services["vision"] == "ok":
                    return True
        except (URLError, OSError, ValueError, KeyError):
            pass
        time.sleep(0.25)
    return False


def run(workdir, database_environment, report=None):
    backend = ROOT / "backend"
    env = _api_environment(backend, database_environment)
    if env is None:
        return MISSING_GROQ_KEY
    catalog = subprocess.run(
        [sys.executable, "-m", "app.db.vietfood_catalog"],
        cwd=workdir,
        env=env,
        check=False,
        timeout=90,
    )
    if catalog.returncode:
        return CATALOG_IMPORT_FAILED
    origin = f"http://127.0.0.1:{loopback_port()}"
    port = origin.rsplit(":", 1)[-1]
    with subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            port,
        ],
        cwd=workdir,
        env=env,
    ) as server:
        try:
            if not _ready(server, origin):
                return API_START_FAILED
            return subprocess.run(
                [
                    shutil.which("node") or "node",
                    str(FRONTEND_RUNNER),
                    "live",
                    str(ROOT / "frontend"),
                    str(workdir),
                    origin,
                    str(report or workdir / "junit.xml"),
                ],
                cwd=workdir,
                env=process_environment(),
                check=False,
                timeout=600,
            ).returncode
        finally:
            if server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)

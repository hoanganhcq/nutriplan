"""Resolve registry commands and collect structured evidence from child processes."""

import math
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile

from app.core.llm_privacy import redact_secrets
from app.services import llm_providers
from app.testing.registry import MYSQL_SCRIPT, ROOT

FRONTEND = ROOT / "frontend"
VITE = FRONTEND / "node_modules/vite/dist/node/index.js"
PLAYWRIGHT = FRONTEND / "node_modules/@playwright/test/cli.js"
VISION_FIXTURE = ROOT / "tests/fixtures/vietfood_demo.jpg"
MAX_REPORT_BYTES = 12 * 1024 * 1024
SAFE_NAME = re.compile(r"^[\w. /&+():,'–-]{1,160}$", re.ASCII)
CODE_LOCATION = re.compile(r"\b([A-Za-z0-9_-]+\.py):(\d{1,6})\b")
REDACTED_TITLES = re.compile(
    r"(?i)\bbearer\s+\S+|\b(?:api[_ -]?key|password|token)\s*[:=]"
)


def _local_vision_ready():
    model_dir = ROOT / "ai/models/vietfood/models"
    return (
        VISION_FIXTURE.is_file()
        and (model_dir / "food_detector.pt").is_file()
        and (model_dir / "portion_foodcnn_v2.pt").is_file()
        and all(find_spec(module) is not None for module in ("torch", "torchvision"))
    )


_REQUIREMENTS = {
    "pytest": (lambda: find_spec("pytest") is not None, "Thiếu pytest của backend."),
    "ruff": (lambda: find_spec("ruff") is not None, "Thiếu ruff của backend."),
    "mysql": (lambda: shutil.which("mysqld") is not None, "Thiếu mysqld trong PATH."),
    "node": (lambda: shutil.which("node") is not None, "Thiếu Node.js trong PATH."),
    "vite": (VITE.is_file, "Thiếu Vite trong frontend/node_modules."),
    "playwright": (PLAYWRIGHT.is_file, "Thiếu Playwright trong frontend/node_modules."),
    "local_vision": (
        _local_vision_ready,
        "Thiếu checkpoint, thư viện hoặc ảnh VietFood.",
    ),
}


def blocked_reason(node):
    if node.unavailable:
        return node.unavailable
    if node.destructive:
        return "Runner hiện chỉ nhận các kiểm thử không phá dữ liệu."
    for requirement in node.requires:
        if requirement == "api_key":
            if reason := llm_providers.smoke_blocker():
                return reason
            continue
        probe, message = _REQUIREMENTS[requirement]
        if not probe():
            return message
    for name in node.targets:
        if not (ROOT / name.split("::", 1)[0]).exists():
            return "Tệp kiểm thử của registry không có trong checkout này."
    if node.tool == "mysql" and not (ROOT / MYSQL_SCRIPT).is_file():
        return "Thiếu trình khởi động MySQL dùng một lần của repo."
    return None


def _child_environment():
    common = {
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "PATHEXT",
        "TMP",
        "TEMP",
        "TMPDIR",
        "USERPROFILE",
        "HOME",
        "LOCALAPPDATA",
        "APPDATA",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "PROGRAMDATA",
    }
    return {
        key: value for key, value in os.environ.items() if key.upper() in common
    } | {
        "PYTHONPATH": os.pathsep.join(map(str, (ROOT / "backend", ROOT))),
        "PYTHONUTF8": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "ENVIRONMENT": "test",
        "DATABASE_URL": "disabled://testing@localhost/nutriplan",
        "VISION_PROVIDER": "unavailable",
        "TESTING_CONSOLE_ENABLED": "false",
        "CONTINUOUS_LEARNING_ENABLED": "false",
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
    }


def command_for(node, directory):
    env = _child_environment()
    report = directory / "junit.xml"
    targets = [str(ROOT / target) for target in node.targets]
    if node.tool == "kb":
        return [sys.executable, str(ROOT / node.file_path), "validate"], env, None
    if node.tool == "ruff":
        return (
            [
                sys.executable,
                "-m",
                "ruff",
                "check",
                "--no-cache",
                str(ROOT / "backend"),
            ],
            env,
            None,
        )
    if node.tool == "pytest":
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-c",
            str(ROOT / "backend/pyproject.toml"),
            "--junitxml",
            str(report),
            "--basetemp",
            str(directory / "pytest"),
            "-m",
            "not integration and not mysql_support",
            *targets,
        ]
        if node.selection:
            command.extend(["-k", node.selection])
        return command, env, report
    if node.tool == "mysql":
        env.update({key: str(directory) for key in ("TMP", "TEMP", "TMPDIR")})
        command = [sys.executable, str(ROOT / MYSQL_SCRIPT)]
        if node.selection == "schema":
            return [*command, "--schema-only"], env, None
        for target in node.targets:
            command.extend(
                ["--pytest-target", str(Path(target).relative_to("backend"))]
            )
        if node.selection == "local_vision":
            env.update(RUN_VIETFOOD_TESTS="1", VIETFOOD_TEST_IMAGE=str(VISION_FIXTURE))
        return [*command, "--junitxml", str(report)], env, report
    if node.tool == "node":
        return (
            [
                shutil.which("node"),
                "--test",
                "--test-concurrency=1",
                "--test-reporter=junit",
                f"--test-reporter-destination={report}",
                *targets,
            ],
            env,
            report,
        )
    if node.tool in {"build", "playwright"}:
        return (
            [
                shutil.which("node"),
                str(Path(__file__).with_name("frontend_runner.mjs")),
                node.tool,
                str(FRONTEND),
                str(directory),
            ],
            env,
            report if node.tool == "playwright" else None,
        )
    raise ValueError("Unsupported registry command")


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _case_name(case):
    name = (case.get("name") or "").split("[", 1)[0]
    # Pytest names are source identifiers. Node/Playwright titles are test source text.
    if (
        SAFE_NAME.fullmatch(name)
        and "@" not in name
        and not REDACTED_TITLES.search(name)
        and redact_secrets(name) == name
    ):
        return name
    return "Ca kiểm thử"


def read_junit(report):
    if report.stat().st_size > MAX_REPORT_BYTES:
        raise ValueError("Too many results to publish")
    root = ET.parse(report).getroot()
    counts = dict(passed=0, failed=0, skipped=0)
    cases = []
    for case in root.iter("testcase"):
        issue = next(
            (child for child in case if child.tag in {"error", "failure"}), None
        )
        status = (
            "failed"
            if issue is not None
            else ("skipped" if case.find("skipped") is not None else "passed")
        )
        counts[status] += 1
        seconds = float(case.get("time") or 0)
        locations = (
            [f"{file}:{line}" for file, line in CODE_LOCATION.findall(issue.text or "")]
            if issue is not None
            else []
        )
        if node_file := case.get("file"):
            match = re.fullmatch(r"[\w-]+\.(?:py|m?js)", Path(node_file).name)
            if match and not locations:
                locations = [match.group()]
        cases.append(
            {
                "name": _case_name(case),
                "status": status,
                "seconds": round(seconds, 3) if _finite(seconds) else 0,
                "locations": list(dict.fromkeys(locations[-3:])),
            }
        )
    # Keep failures first when a suite has more cases than the UI shows.
    cases.sort(key=lambda case: case["status"] != "failed")
    return counts, cases[:250]


def _interrupt(process):
    try:
        if os.name == "nt":
            system_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
            taskkill = system_root / "System32/taskkill.exe"
            subprocess.run(
                [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=8,
                check=False,
            )
        else:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                pass
            os.killpg(process.pid, signal.SIGKILL)
    except (OSError, subprocess.TimeoutExpired):
        pass
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)


def execute(node, cancelled):
    if reason := blocked_reason(node):
        return {"status": "blocked", "reason": reason}
    if node.tool == "llm_smoke":
        if cancelled():
            return {"status": "skipped", "reason": "Lượt chạy đã được hủy."}
        result = llm_providers.smoke()
        llm_providers.record("live_smoke", result)
        if cancelled():
            return {"status": "skipped", "reason": "Lượt chạy đã được hủy."}
        report = {"llm": llm_providers.metadata(result)}
        if result.value is None:
            return report | {
                "status": "failed",
                "reason": "Provider chưa trả nội dung tổng hợp hợp lệ.",
            }
        return report | {"status": "passed"}
    if os.name == "nt":
        options = {
            "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP
            | subprocess.BELOW_NORMAL_PRIORITY_CLASS
            | subprocess.CREATE_NO_WINDOW
        }
    else:
        options = {"start_new_session": True}

    started = time.monotonic()
    with (
        TemporaryDirectory(prefix="nutriplan-console-") as scratch,
        TemporaryFile() as out,
    ):
        directory = Path(scratch)
        command, environment, report = command_for(node, directory)
        if os.name != "nt" and (nice := shutil.which("nice")):
            command = [nice, "-n", "10", *command]
        with subprocess.Popen(
            command,
            cwd=directory,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.STDOUT,
            **options,
        ) as process:
            try:
                while process.poll() is None:
                    if cancelled():
                        return {"status": "skipped", "reason": "Lượt chạy đã được hủy."}
                    if time.monotonic() - started > node.timeout_s:
                        return {
                            "status": "failed",
                            "reason": "Vượt thời hạn chạy kiểm thử.",
                        }
                    time.sleep(0.25)
                if node.tool == "playwright" and process.returncode == 78:
                    return {
                        "status": "blocked",
                        "reason": "Thiếu Chromium của Playwright.",
                    }
                if node.tool == "playwright" and process.returncode == 79:
                    return {
                        "status": "blocked",
                        "reason": "Cổng preview của repo đang được sử dụng.",
                    }
                if report and report.is_file():
                    counts, cases = read_junit(report)
                    if process.returncode == 0 and not counts["failed"]:
                        status = "passed" if counts["passed"] else "skipped"
                        if counts["passed"] and counts["skipped"]:
                            status = "warning"
                    else:
                        status = "failed"
                    return {
                        "status": status,
                        "counts": counts,
                        "cases": cases,
                        "exit_code": process.returncode,
                    }
                if report:
                    return {
                        "status": "failed",
                        "exit_code": process.returncode,
                        "reason": "Tiến trình không tạo được báo cáo JUnit.",
                    }
                return {
                    "status": "passed" if process.returncode == 0 else "failed",
                    "exit_code": process.returncode,
                }
            finally:
                if process.poll() is None:
                    _interrupt(process)

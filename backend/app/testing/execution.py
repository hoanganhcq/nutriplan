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
from app.testing.environment import mysql_binary, process_environment
from app.testing.live_browser import (
    API_START_FAILED,
    CATALOG_IMPORT_FAILED,
    MISSING_GROQ_KEY,
)
from app.testing.registry import LINUX_SCRIPT, MYSQL_SCRIPT, ROOT

FRONTEND = ROOT / "frontend"
VITE = FRONTEND / "node_modules/vite/dist/node/index.js"
PLAYWRIGHT = FRONTEND / "node_modules/@playwright/test/cli.js"
VISION_FIXTURE = Path("data/FE_images/an-gi-94-16715878747321412948503.jpg")
VISION_PACKAGE = Path("ai/models/vietfood")
VISION_FILES = (
    VISION_FIXTURE,
    VISION_PACKAGE / "classes.json",
    VISION_PACKAGE / "config.json",
    VISION_PACKAGE / "manifest.json",
    VISION_PACKAGE / "models/food_detector.pt",
    VISION_PACKAGE / "models/portion_foodcnn_v2.pt",
)
VISION_MODULES = ("torch", "torchvision", "ultralytics", "PIL", "jsonschema")
VISION_OPTIONAL_NODES = {"ai_contract_ci", "backend_mysql", "vision_http_providers"}
MAX_REPORT_BYTES = 12 * 1024 * 1024
SAFE_NAME = re.compile(r"^[\w. /&+():,'–-]{1,160}$", re.ASCII)
CODE_LOCATION = re.compile(r"\b([A-Za-z0-9_.-]+\.(?:py|m?js)):(\d{1,6})\b")
REDACTED_TITLES = re.compile(
    r"(?i)\bbearer\s+\S+|\b(?:api[_ -]?key|password|token)\s*[:=]"
)


def diagnostic(cause, reason, action):
    return {"cause": cause, "reason": reason, "action": action}


def _vision_blocker():
    missing_files = [
        path.as_posix() for path in VISION_FILES if not (ROOT / path).is_file()
    ]
    if missing_files:
        return diagnostic(
            "L2",
            f"Checkout thiếu tệp VietFood {', '.join(missing_files)}.",
            "Khôi phục các tệp trên từ Git của nhánh đang kiểm thử rồi chạy lại.",
        )
    missing_modules = [module for module in VISION_MODULES if find_spec(module) is None]
    if missing_modules:
        return diagnostic(
            "L2",
            f"Venv backend thiếu module Vision {', '.join(missing_modules)}.",
            "Cài gói Vision theo docs/RUNNING.md vào backend/.venv rồi chạy lại.",
        )
    return None


_REQUIREMENTS = {
    "pytest": (
        lambda: find_spec("pytest"),
        "Thiếu pytest.",
        "Cài gói backend[dev] vào venv.",
    ),
    "ruff": (
        lambda: find_spec("ruff"),
        "Thiếu Ruff.",
        "Cài gói backend[dev] vào venv.",
    ),
    "mysql": (
        mysql_binary,
        "Không tìm thấy mysqld cho cơ sở dữ liệu tạm.",
        "Thêm thư mục bin của MySQL Server vào PATH của backend.",
    ),
    "node": (
        lambda: shutil.which("node"),
        "Thiếu Node.js trong PATH.",
        "Chạy backend trong môi trường có Node.js của dự án.",
    ),
    "vite": (
        VITE.is_file,
        "Thiếu Vite trong frontend/node_modules.",
        "Chạy npm ci trong frontend/.",
    ),
    "playwright": (
        PLAYWRIGHT.is_file,
        "Thiếu Playwright trong frontend/node_modules.",
        "Chạy npm ci rồi npx playwright install chromium trong frontend/.",
    ),
    "groq": (
        lambda: llm_providers.provider("groq"),
        "Thiếu cấu hình Groq hợp lệ cho E2E.",
        "Điền GROQ_API_KEY trong backend/.env rồi khởi động lại backend.",
    ),
    "docker": (
        lambda: shutil.which("docker"),
        "Thiếu Docker CLI.",
        "Chạy job linux-image trên môi trường có Docker Linux.",
    ),
}


def blocked_diagnostic(node):
    if node.unavailable:
        return diagnostic(
            "L3", node.unavailable, "Đáp ứng tiền điều kiện của ô kiểm thử."
        )
    if node.destructive:
        return diagnostic(
            "L3",
            "Ô có thao tác phá dữ liệu.",
            "Chạy trong môi trường riêng với xác nhận của người quản lý dữ liệu.",
        )
    for requirement in node.requires:
        if requirement == "local_vision":
            if blocker := _vision_blocker():
                return blocker
            continue
        if requirement == "api_key":
            if reason := llm_providers.smoke_blocker():
                return diagnostic(
                    "L3",
                    reason,
                    "Cấu hình khóa provider trong backend/.env rồi nạp lại backend.",
                )
            continue
        probe, message, action = _REQUIREMENTS[requirement]
        if not probe():
            return diagnostic(
                "L3" if requirement in {"groq", "docker"} else "L2", message, action
            )
    for name in node.targets:
        if not (ROOT / name.split("::", 1)[0]).exists():
            return diagnostic(
                "L1",
                f"Thiếu tệp đã đăng ký {name}.",
                "Đồng bộ tệp kiểm thử với nhánh đang chạy.",
            )
    if node.tool in {"mysql", "live_browser"} and not (ROOT / MYSQL_SCRIPT).is_file():
        return diagnostic("L1", "Thiếu launcher MySQL.", f"Khôi phục {MYSQL_SCRIPT}.")
    return None


def blocked_reason(node):
    return (blocked_diagnostic(node) or {}).get("reason")


def _child_environment():
    return process_environment() | {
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
    run_vision = node.id in VISION_OPTIONAL_NODES and _vision_blocker() is None
    if run_vision:
        env["RUN_VISION_REAL"] = "1"
        if node.id == "ai_contract_ci" and sys.platform == "win32":
            env["RUN_VISION_LIFECYCLE"] = "1"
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
    if node.tool in {"mysql", "live_browser"}:
        env.update({key: str(directory) for key in ("TMP", "TEMP", "TMPDIR")})
        command = [sys.executable, str(ROOT / MYSQL_SCRIPT)]
        if node.tool == "live_browser":
            return [*command, "--browser-e2e", "--junitxml", str(report)], env, report
        if node.selection == "schema":
            return [*command, "--schema-only"], env, None
        for target in node.targets:
            command.extend(
                ["--pytest-target", str(Path(target).relative_to("backend"))]
            )
        if node.selection == "local_vision" or run_vision:
            env.update(
                RUN_VIETFOOD_TESTS="1", VIETFOOD_TEST_IMAGE=str(ROOT / VISION_FIXTURE)
            )
        return [*command, "--junitxml", str(report)], env, report
    if node.tool == "linux_image":
        return (
            [sys.executable, str(ROOT / LINUX_SCRIPT), "--run-id", directory.name],
            env,
            None,
        )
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


def _skip_diagnostic(element, vision_blocker):
    message = (element.get("message") or "").removeprefix("Skipped: ").strip()
    if message in {
        "Local model opt-in",
        "opt-in real checkpoint inference",
        "opt-in real model E2E",
        "opt-in real model lifecycle",
    }:
        if vision_blocker:
            return vision_blocker
        return diagnostic(
            "L2",
            message,
            "Kiểm tra checkpoint, thư viện inference và ảnh mẫu rồi chạy lại.",
        )
    if message == "Windows DPAPI/lifecycle":
        return diagnostic(
            "L3",
            "Ca này yêu cầu vòng đời tiến trình Windows và DPAPI.",
            "Chạy ô AI trên Windows để kiểm tra phần này.",
        )
    return diagnostic(
        "Cần kiểm tra",
        "Bộ kiểm thử báo bỏ qua ca này.",
        "Xem điều kiện skip trong ca có tên hiển thị rồi chạy lại.",
    )


def read_junit(report, *, vision_blocker=None):
    if report.stat().st_size > MAX_REPORT_BYTES:
        raise ValueError("Too many results to publish")
    root = ET.parse(report).getroot()
    counts = dict(passed=0, failed=0, skipped=0)
    cases = []
    for case in root.iter("testcase"):
        issue = next(
            (child for child in case if child.tag in {"error", "failure"}), None
        )
        skipped = case.find("skipped")
        status = (
            "failed"
            if issue is not None
            else ("skipped" if skipped is not None else "passed")
        )
        counts[status] += 1
        seconds = float(case.get("time") or 0)
        locations = []
        if issue is not None:
            failure = f"{issue.get('message', '')}\n{issue.text or ''}"
            locations = [
                f"{file}:{line}"
                for file, line in CODE_LOCATION.findall(failure)
                if redact_secrets(file) == file
            ]
        if node_file := case.get("file"):
            match = re.fullmatch(r"[\w.-]+\.(?:py|m?js)", Path(node_file).name)
            if (
                match
                and not locations
                and redact_secrets(match.group()) == match.group()
            ):
                locations = [match.group()]
        cases.append(
            {
                "name": _case_name(case),
                "status": status,
                "seconds": round(seconds, 3) if _finite(seconds) else 0,
                "locations": list(dict.fromkeys(locations[-3:])),
                **(
                    _skip_diagnostic(skipped, vision_blocker)
                    if skipped is not None
                    else {}
                ),
            }
        )
    # Failure and skip evidence takes priority over passed cases.
    cases.sort(key=lambda case: ("failed", "skipped", "passed").index(case["status"]))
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


_BROWSER_BLOCKERS = {
    78: diagnostic(
        "L2",
        "Thiếu Chromium của Playwright.",
        "Chạy npx playwright install chromium trong frontend/.",
    ),
    79: diagnostic(
        "L2",
        "Cổng preview Playwright đang được sử dụng.",
        "Dừng phiên preview ở cổng 4173 rồi chạy lại.",
    ),
}
_LIVE_BROWSER_RESULTS = {
    MISSING_GROQ_KEY: {"status": "blocked"}
    | diagnostic(
        "L3", "Thiếu GROQ_API_KEY.", "Điền khóa Groq trong backend/.env và chạy lại."
    ),
    API_START_FAILED: {"status": "failed"}
    | diagnostic(
        "L1",
        "Backend live không đạt readiness với MySQL và VietFood.",
        "Chạy lại launcher --browser-e2e để xác định bước startup không đạt.",
    ),
    CATALOG_IMPORT_FAILED: {"status": "failed"}
    | diagnostic(
        "L1",
        "Nhập danh mục VietFood vào database tạm thất bại.",
        "Kiểm tra lệnh app.db.vietfood_catalog và migration của nhánh.",
    ),
}
_LINUX_BLOCKERS = {
    83: diagnostic(
        "L2",
        "Không kết nối được Docker daemon.",
        "Khởi động Docker Desktop rồi thử docker info.",
    ),
    84: diagnostic(
        "L3",
        "Docker context hiện tại không phải daemon Linux cục bộ.",
        "Chọn Linux containers trên máy QA hoặc chạy job linux-image trong CI.",
    ),
}
_LINUX_PHASES = {
    "build": (
        "Dựng ảnh API Linux thất bại.",
        "Kiểm tra docker build -f backend/Dockerfile .",
    ),
    "mysql": (
        "MySQL 8.4 tạm không khởi động được.",
        "Kiểm tra ảnh mysql:8.4 và dung lượng Docker Desktop.",
    ),
    "schema": (
        "Kiểm tra migration lặp lại trong ảnh triển khai thất bại.",
        "Đối chiếu schema_admin trong job linux-image.",
    ),
    "image": (
        "Probe ảnh API, staging gate hoặc dữ liệu trong ảnh thất bại.",
        "Đối chiếu smoke_ci_image.py và các bước kiểm tra ảnh trong CI.",
    ),
    "readiness": (
        "Ảnh API không báo mất readiness đúng khi MySQL tạm dừng.",
        "Kiểm tra phản hồi health/ready của ảnh với script smoke_ci_image.py.",
    ),
}


def _exit_diagnostic(node, directory, exit_code):
    if node.tool in {"playwright", "live_browser"} and exit_code in _BROWSER_BLOCKERS:
        return {"status": "blocked"} | _BROWSER_BLOCKERS[exit_code]
    if node.tool == "live_browser":
        return _LIVE_BROWSER_RESULTS.get(exit_code)
    if node.tool == "linux_image":
        if exit_code in _LINUX_BLOCKERS:
            return {"status": "blocked"} | _LINUX_BLOCKERS[exit_code]
        if exit_code:
            file = directory / "linux-image-step"
            phase = file.read_text(encoding="ascii").strip() if file.is_file() else ""
            reason, action = _LINUX_PHASES.get(
                phase,
                (
                    "Tiến trình kiểm định ảnh Linux bị lỗi.",
                    "Chạy job linux-image để xem chi tiết của bước bị lỗi.",
                ),
            )
            return {"status": "failed"} | diagnostic("L1", reason, action)
    return None


def _junit_result(report, exit_code, *, vision_blocker=None):
    counts, cases = read_junit(report, vision_blocker=vision_blocker)
    details = {}
    if exit_code or counts["failed"]:
        status = "failed"
        reason = f"Bộ kiểm thử có {counts['failed']} ca lỗi, mã thoát {exit_code}."
        if first_failure := next(
            (case for case in cases if case["status"] == "failed"), None
        ):
            reason += f" Ca lỗi đầu tiên là {first_failure['name']}."
        details = diagnostic(
            "L1",
            reason,
            "Chạy lại ca lỗi theo tên và vị trí mã trong báo cáo.",
        )
    elif counts["skipped"]:
        status = "warning" if counts["passed"] else "skipped"
        first = next(case for case in cases if case["status"] == "skipped")
        details = diagnostic(
            first["cause"],
            f"{counts['skipped']} ca được bỏ qua. {first['reason']}",
            first["action"],
        )
    elif counts["passed"]:
        status = "passed"
    else:
        status = "failed"
        details = diagnostic(
            "L1",
            "Runner không thực thi ca nào.",
            "Kiểm tra bộ lọc và tệp được chọn bởi registry.",
        )
    return {
        "status": status,
        "counts": counts,
        "cases": cases,
        "exit_code": exit_code,
    } | details


def execute(node, cancelled):
    if blocker := blocked_diagnostic(node):
        return {"status": "blocked"} | blocker
    if node.tool == "llm_smoke":
        if cancelled():
            return {"status": "skipped", "reason": "Lượt chạy đã được hủy."}
        result = llm_providers.smoke()
        llm_providers.record("live_smoke", result)
        if cancelled():
            return {"status": "skipped", "reason": "Lượt chạy đã được hủy."}
        report = {"llm": llm_providers.metadata(result)}
        if result.value is None:
            return (
                report
                | {"status": "failed"}
                | diagnostic(
                    "L3",
                    "Provider chưa trả nội dung tổng hợp hợp lệ.",
                    "Kiểm tra mã lỗi, quyền truy cập model và hạn mức của provider.",
                )
            )
        return report | {"status": "passed"}
    if os.name == "nt":
        # Cancellation uses taskkill on the owned tree. A new process group
        # would suppress Ctrl+C for the Windows lifecycle test.
        options = {
            "creationflags": subprocess.BELOW_NORMAL_PRIORITY_CLASS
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
        vision_blocker = (
            _vision_blocker()
            if node.id in VISION_OPTIONAL_NODES and "RUN_VISION_REAL" not in environment
            else None
        )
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
                        return {"status": "failed"} | diagnostic(
                            "Cần kiểm tra",
                            f"Kiểm thử vượt thời hạn {node.timeout_s} giây.",
                            "Chạy riêng ô để xác định bước đang chờ.",
                        )
                    time.sleep(0.25)
                if failure := _exit_diagnostic(node, directory, process.returncode):
                    return failure | {"exit_code": process.returncode}
                if report and report.is_file():
                    return _junit_result(
                        report, process.returncode, vision_blocker=vision_blocker
                    )
                if report:
                    return {
                        "status": "failed",
                        "exit_code": process.returncode,
                    } | diagnostic(
                        "L1",
                        "Tiến trình không tạo được báo cáo JUnit.",
                        "Kiểm tra lệnh đã đăng ký và mã thoát của runner.",
                    )
                if process.returncode:
                    return {
                        "status": "failed",
                        "exit_code": process.returncode,
                    } | diagnostic(
                        "L1",
                        f"Lệnh kiểm thử thoát với mã {process.returncode}.",
                        "Chạy riêng lệnh được hiển thị trong chi tiết ô.",
                    )
                return {
                    "status": "passed",
                    "exit_code": process.returncode,
                }
            finally:
                if process.poll() is None:
                    _interrupt(process)
                    if node.tool == "linux_image":
                        subprocess.run(
                            [*command, "--cleanup-only"],
                            cwd=directory,
                            env=environment,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=55,
                            check=False,
                        )

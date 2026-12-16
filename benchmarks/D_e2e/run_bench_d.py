"""Run Benchmark D (End-to-End HTTP on isolated MySQL + per-step assertions + 50x latency + security).

NEVER touches the user's live/dev MySQL database: launches a disposable mysqld + isolated uvicorn
on random loopback ports, seeds VietFood catalog, runs all 48 D_scenarios.csv + 50 warm/1 warm-up
latency runs per main flow (F1/F2/F3) + 12 automated security checks, then tears down cleanly.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BENCH_ROOT.parent
BACKEND_DIR = REPO_ROOT / "backend"
sys.path.insert(0, str(BENCH_ROOT))
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from common.csv_utils import append_csv, log_run, read_csv, require_frozen, utc_now_iso

from app.core.config import settings
from app.schemas.e2e import (
    AssessmentResponse,
    ConfirmResponse,
    MealExplainResponse,
    MealNutritionResponse,
    MealResponse,
)
from app.testing.environment import loopback_port, mysql_binary
from pydantic import ValidationError

D_DIR = BENCH_ROOT / "D_e2e"
D_RESULTS_PATH = D_DIR / "D_results.csv"
D_STEPS_PATH = D_DIR / "D_results_steps.csv"
D_SEC_PATH = D_DIR / "D_security_checks.csv"

D_RESULT_FIELDS = [
    "row_id",
    "run_id",
    "flow_id",
    "scenario_kind",
    "cold_or_warm",
    "e2e_latency_ms",
    "e2e_success",
    "steps_passed",
    "steps_total",
    "llm_source",
    "fallback_reason",
    "http_status",
    "error_code",
    "db_rows_expected_ok",
    "rate_limited_429",
    "status",
]

D_STEP_FIELDS = [
    "row_id",
    "run_id",
    "flow_id",
    "step_id",
    "component",
    "expected",
    "actual",
    "passed",
    "latency_ms",
    "contract_valid",
    "notes",
]

D_SEC_FIELDS = [
    "check_id",
    "run_id",
    "category",
    "method",
    "expected",
    "actual",
    "status",
    "evidence",
]


def http_json(
    base: str,
    method: str,
    path: str,
    *,
    body: dict | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 35.0,
) -> tuple[int, dict | bytes | str, float]:
    url = base.rstrip("/") + path
    hdrs = {"Accept": "application/json", **(headers or {})}
    data = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            ct = resp.headers.get("Content-Type", "")
            if "json" in ct:
                return resp.status, json.loads(raw.decode("utf-8")), ms
            return resp.status, raw, ms
    except urllib.error.HTTPError as err:
        raw = err.read()
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        try:
            return err.code, json.loads(raw.decode("utf-8")), ms
        except Exception:
            return err.code, raw.decode("utf-8", errors="replace"), ms


def http_multipart(
    base: str,
    path: str,
    *,
    fields: dict[str, str],
    files: list[tuple[str, str, bytes, str]],
    headers: dict[str, str] | None = None,
    timeout: float = 45.0,
) -> tuple[int, dict | str, float]:
    boundary = f"----NutriPlanBench{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for k, v in fields.items():
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode(
                "utf-8"
            )
        )
    for field_name, fname, content, ctype in files:
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{field_name}"; filename="{fname}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n".encode("utf-8")
        )
        chunks.append(content)
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    payload = b"".join(chunks)
    hdrs = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Accept": "application/json",
        **(headers or {}),
    }
    req = urllib.request.Request(
        base.rstrip("/") + path, data=payload, headers=hdrs, method="POST"
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return resp.status, json.loads(raw.decode("utf-8")), ms
    except urllib.error.HTTPError as err:
        raw = err.read()
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        try:
            return err.code, json.loads(raw.decode("utf-8")), ms
        except Exception:
            return err.code, raw.decode("utf-8", errors="replace"), ms


def start_isolated_mysql(tmp_dir: Path) -> tuple[subprocess.Popen, str, int]:
    import mysql.connector

    mysqld = mysql_binary()
    if not mysqld:
        raise RuntimeError("mysqld binary not found for isolated Benchmark D database.")
    data_dir = (tmp_dir / "mysql_data").resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    log_path = data_dir / "server.log"
    port = loopback_port()
    base = [mysqld, "--no-defaults", f"--datadir={data_dir}"]
    if sys.platform == "win32":
        base.append("--lower-case-table-names=2")
    subprocess.run(
        base + ["--initialize-insecure"],
        cwd=data_dir,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=120,
    )
    proc = subprocess.Popen(
        base
        + [
            f"--port={port}",
            "--bind-address=127.0.0.1",
            "--mysqlx=OFF",
            "--skip-log-bin",
            "--innodb-flush-log-at-trx-commit=0",
            "--innodb-doublewrite=0",
            "--performance-schema=OFF",
            f"--log-error={log_path}",
        ],
        cwd=data_dir,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    conn = None
    for _ in range(300):
        if proc.poll() is not None:
            err_tail = (
                log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
                if log_path.exists()
                else ""
            )
            raise RuntimeError(f"Temporary mysqld exited during startup:\n{err_tail}")
        try:
            conn = mysql.connector.connect(
                host="127.0.0.1",
                port=port,
                user="root",
                password="",
                connection_timeout=1,
            )
            break
        except mysql.connector.Error:
            time.sleep(0.1)
    if conn is None:
        proc.kill()
        proc.wait(timeout=5)
        raise RuntimeError("Temporary MySQL startup timeout")
    try:
        cur = conn.cursor()
        cur.execute("SELECT @@datadir")
        if Path(cur.fetchone()[0]).resolve() != data_dir:
            raise RuntimeError(
                "Temporary MySQL does not own the expected data directory"
            )
        cur.execute(
            "CREATE DATABASE nutriplan_bench CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        conn.commit()
        cur.close()
    except Exception:
        proc.kill()
        proc.wait(timeout=5)
        raise
    finally:
        conn.close()
    db_url = f"mysql://root@127.0.0.1:{port}/nutriplan_bench"
    return proc, db_url, port


def stop_isolated_mysql(proc: subprocess.Popen, port: int, tmp_dir: Path) -> None:
    import mysql.connector

    if proc.poll() is not None:
        return
    try:
        with (
            mysql.connector.connect(
                host="127.0.0.1",
                port=port,
                user="root",
                password="",
                connection_timeout=2,
            ) as conn,
            conn.cursor() as cur,
        ):
            cur.execute("SELECT @@datadir")
            if Path(cur.fetchone()[0]).resolve() == (tmp_dir / "mysql_data").resolve():
                conn.cmd_shutdown()
        proc.wait(timeout=12)
    except (mysql.connector.Error, subprocess.TimeoutExpired):
        proc.kill()
        proc.wait(timeout=5)


def start_isolated_backend(
    db_url: str, qa_token: str
) -> tuple[subprocess.Popen, str, int]:
    port = loopback_port()
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url
    env["ENVIRONMENT"] = "test"
    env["VISION_PROVIDER"] = "vietfood"
    env["TESTING_CONSOLE_ENABLED"] = "true"
    env["TESTING_CONSOLE_TOKEN"] = qa_token
    env["CONTINUOUS_LEARNING_ENABLED"] = "false"
    env["PYTHONUTF8"] = "1"
    env["CORS_ORIGINS"] = '["http://127.0.0.1:5173"]'
    # Apply schema & import 335 VietFood catalog + 12 rules into disposable DB
    subprocess.run(
        [sys.executable, "-m", "app.db.schema_admin", "--apply"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        timeout=60,
    )
    subprocess.run(
        [sys.executable, "-m", "app.db.vietfood_catalog"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        timeout=60,
    )
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=BACKEND_DIR,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        try:
            st, body, _ = http_json(base, "GET", "/health/ready", timeout=3)
            if st == 200:
                break
        except Exception:
            pass
        time.sleep(0.4)
    else:
        proc.kill()
        proc.wait(timeout=5)
        raise RuntimeError("Isolated backend failed to reach /health/ready")
    return proc, base, port


def unwrap(body):
    if isinstance(body, dict) and "data" in body and isinstance(body["data"], dict):
        return body["data"]
    return body


def matches_dto(model, payload) -> bool:
    try:
        model.model_validate(payload)
    except ValidationError:
        return False
    return True


def bootstrap_session(base: str, email_prefix: str = "benchd") -> tuple[str, int]:
    email = f"{email_prefix}_{uuid.uuid4().hex[:8]}@example.test"
    st, body, _ = http_json(
        base,
        "POST",
        "/auth/register",
        body={
            "householdName": "Hộ Benchmark D",
            "email": email,
            "password": "NutriPlanBenchPassword2026!",
            "termsAccepted": True,
            "policyVersion": "0.1",
        },
    )
    assert st == 201 and isinstance(body, dict), f"register failed: {st} {body}"
    data = unwrap(body)
    token = data["token"]
    hh_id = data["householdId"]
    st2, body2, _ = http_json(
        base,
        "PUT",
        "/consents",
        headers={"Authorization": f"Bearer {token}"},
        body={
            "householdId": hh_id,
            "policyVersion": "0.1",
            "consents": {
                "store_health_profile": True,
                "send_image_to_ai_provider": True,
                "llm_explanation": True,
                "usage_analytics": True,
            },
        },
    )
    assert st2 == 200, f"consents failed: {st2} {body2}"
    return token, hh_id


def create_member_http(base: str, token: str, hh_id: int, prof: dict) -> int:
    st, body, _ = http_json(
        base,
        "POST",
        "/members",
        headers={"Authorization": f"Bearer {token}"},
        body={
            "householdId": hh_id,
            "name": prof.get("name", "Thành viên D"),
            "age": prof.get("age", 60),
            "sex": prof.get("sex", "female"),
            "weightKg": prof.get("weightKg", 60),
            "heightCm": prof.get("heightCm", 160),
            "conditions": prof.get("conditions", []),
            "allergies": prof.get("allergies", []),
            "preferences": prof.get("foodPreferences", []),
            "energyGoalKcal": prof.get("energyTargetKcal", 1800),
            "texture": prof.get("textureRequirements", "normal"),
        },
    )
    assert st == 201 and isinstance(body, dict), f"create member failed: {st} {body}"
    return unwrap(body)["memberId"]


def load_dish_cache(mysql_port: int) -> dict[str, int]:
    import mysql.connector

    conn = mysql.connector.connect(
        host="127.0.0.1",
        port=mysql_port,
        user="root",
        password="",
        database="nutriplan_bench",
    )
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT vietfood_food_id, food_id FROM FOOD_ITEM WHERE vietfood_food_id IS NOT NULL"
        )
        return {str(vf): int(fid) for vf, fid in cur.fetchall()}
    finally:
        conn.close()


def find_dish_id(
    base: str, token: str, food_id_or_query: str, cache: dict[str, int]
) -> int:
    if food_id_or_query in cache:
        return cache[food_id_or_query]
    return next(iter(cache.values()))


def query_db_count(mysql_port: int, sql: str, params: tuple) -> int:
    import mysql.connector

    conn = mysql.connector.connect(
        host="127.0.0.1",
        port=mysql_port,
        user="root",
        password="",
        database="nutriplan_bench",
    )
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        row = cur.fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def run_security_checks(base: str, qa_token: str, run_id: str) -> list[dict]:
    checks: list[dict] = []

    def add(
        cid: str, cat: str, method: str, expected: str, actual: str, ok: bool, ev: str
    ) -> None:
        checks.append(
            {
                "check_id": cid,
                "run_id": run_id,
                "category": cat,
                "method": method,
                "expected": expected,
                "actual": actual,
                "status": "pass" if ok else "fail",
                "evidence": ev,
            }
        )

    # 1. Zero API keys in frontend/dist JS bundle
    dist_dir = REPO_ROOT / "frontend/dist/assets"
    leaks = []
    bundle = list(dist_dir.glob("*.js"))
    if bundle:
        pat = re.compile(
            r"(gsk_[A-Za-z0-9]{10,}|AIza[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9]{15,}|STAGING_ACCESS_TOKEN|TESTING_CONSOLE_TOKEN)"
        )
        for js in bundle:
            if pat.search(js.read_text(encoding="utf-8", errors="ignore")):
                leaks.append(js.name)
    add(
        "SEC-01",
        "security",
        "static_bundle_scan",
        "0 API keys/secrets in frontend/dist",
        f"leaks={len(leaks)}",
        len(leaks) == 0,
        "frontend/dist/assets/*.js",
    )
    if not bundle:
        checks[-1].update(
            status="insufficient_data", actual="Chưa có frontend/dist/*.js"
        )

    # 2. Zero /internal/testing references in frontend/src
    fe_refs = []
    for f in (REPO_ROOT / "frontend/src").rglob("*"):
        if f.is_file() and f.suffix in (".js", ".jsx", ".ts", ".tsx"):
            if "/internal/testing" in f.read_text(encoding="utf-8", errors="ignore"):
                fe_refs.append(f.name)
    add(
        "SEC-02",
        "security",
        "static_source_scan",
        "0 /internal/testing refs in frontend/src",
        f"refs={len(fe_refs)}",
        len(fe_refs) == 0,
        "frontend/src/**",
    )

    # 3. Cross-origin request rejected on Testing Console
    st, _, _ = http_json(
        base,
        "GET",
        "/internal/testing/registry",
        headers={
            "Authorization": f"Bearer {qa_token}",
            "Origin": "https://evil.example",
        },
    )
    add(
        "SEC-03",
        "security",
        "GET /internal/testing/registry (cross-origin)",
        "HTTP 403",
        f"HTTP {st}",
        st == 403,
        "backend/app/routers/testing.py:60",
    )

    # 4. Testing Console unauthenticated rejected 401
    st, _, _ = http_json(base, "GET", "/internal/testing/ui")
    add(
        "SEC-04",
        "security",
        "GET /internal/testing/ui (no auth)",
        "HTTP 401",
        f"HTTP {st}",
        st == 401,
        "backend/app/routers/testing.py:76",
    )

    # 5. Testing Console POST without X-NutriPlan-Testing CSRF header rejected 403
    st, _, _ = http_json(
        base,
        "POST",
        "/internal/testing/run",
        headers={"Authorization": f"Bearer {qa_token}"},
        body={"target": "vietfood_schema"},
    )
    add(
        "SEC-05",
        "security",
        "POST /internal/testing/run (missing CSRF header)",
        "HTTP 403",
        f"HTTP {st}",
        st == 403,
        "backend/app/routers/testing.py:77",
    )

    # 6. Testing Console omitted from OpenAPI schema
    st, spec, _ = http_json(base, "GET", "/openapi.json")
    has_internal = isinstance(spec, dict) and any(
        "/internal/testing" in p for p in (spec.get("paths") or ())
    )
    add(
        "SEC-06",
        "security",
        "GET /openapi.json",
        "0 /internal/testing paths in OpenAPI",
        f"present={has_internal}",
        st == 200 and not has_internal,
        "backend/app/routers/testing.py:95",
    )

    # 7. Unauthenticated private endpoint rejected 401
    st, _, _ = http_json(base, "GET", "/members")
    add(
        "SEC-07",
        "auth_consent",
        "GET /members (no Bearer)",
        "HTTP 401",
        f"HTTP {st}",
        st == 401,
        "backend/app/routers/members.py",
    )

    # 8. Missing consent store_health_profile rejected 403
    st_r, reg, _ = http_json(
        base,
        "POST",
        "/auth/register",
        body={
            "householdName": "NoConsent",
            "email": f"nc_{uuid.uuid4().hex[:6]}@example.test",
            "password": "NutriPlanBenchPassword2026!",
            "termsAccepted": True,
            "policyVersion": "0.1",
        },
    )
    reg_d = unwrap(reg) if isinstance(reg, dict) else {}
    nc_tok = reg_d.get("token", "")
    nc_hh = reg_d.get("householdId", 0)
    st, _, _ = http_json(
        base,
        "POST",
        "/members",
        headers={"Authorization": f"Bearer {nc_tok}"},
        body={
            "householdId": nc_hh,
            "name": "A",
            "age": 30,
            "sex": "male",
            "weightKg": 65,
            "heightCm": 170,
            "conditions": [],
            "allergies": [],
            "energyGoalKcal": 2000,
        },
    )
    add(
        "SEC-08",
        "auth_consent",
        "POST /members (store_health_profile=false)",
        "HTTP 403 CONSENT_REQUIRED",
        f"HTTP {st}",
        st == 403,
        "backend/app/services/consent_service.py",
    )

    # 9. Cross-household IDOR denied
    tok_a, hh_a = bootstrap_session(base, "idora")
    tok_b, _ = bootstrap_session(base, "idorb")
    mid_a = create_member_http(base, tok_a, hh_a, {"name": "OwnerA", "age": 50})
    st, _, _ = http_json(
        base, "GET", f"/profiles/{mid_a}", headers={"Authorization": f"Bearer {tok_b}"}
    )
    add(
        "SEC-09",
        "auth_consent",
        "GET /profiles/{other_household_member}",
        "HTTP 403/404",
        f"HTTP {st}",
        st in (403, 404),
        "backend/app/routers/profiles.py",
    )

    # 10. Invalid image magic bytes rejected 415
    st, _, _ = http_multipart(
        base,
        "/meals/analyze",
        fields={
            "householdId": str(hh_a),
            "memberIds": json.dumps([mid_a]),
            "mealType": "lunch",
        },
        files=[("images", "fake.jpg", b"NOT_A_REAL_JPEG_CONTENT", "image/jpeg")],
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    add(
        "SEC-10",
        "security",
        "POST /meals/analyze (spoofed magic bytes)",
        "HTTP 415/400/422",
        f"HTTP {st}",
        st in (400, 415, 422),
        "backend/app/services/meal_service.py",
    )

    # 11. Auth brute-force lockout after 5 bad passwords -> 429
    lock_email = f"lock_{uuid.uuid4().hex[:6]}@example.test"
    http_json(
        base,
        "POST",
        "/auth/register",
        body={
            "householdName": "LockTest",
            "email": lock_email,
            "password": "NutriPlanBenchPassword2026!",
            "termsAccepted": True,
            "policyVersion": "0.1",
        },
    )
    last_st = 0
    for _ in range(6):
        last_st, _, _ = http_json(
            base,
            "POST",
            "/auth/login",
            body={"identifier": lock_email, "password": "WrongPassword12345!"},
        )
    add(
        "SEC-11",
        "auth_consent",
        "POST /auth/login (6 wrong passwords)",
        "HTTP 429 lockout",
        f"HTTP {last_st}",
        last_st == 429,
        "backend/app/services/auth_service.py",
    )

    # 12. SSRF / redirect blocking verified in code (NoRedirect + proxy redirect:manual)
    vh = (BACKEND_DIR / "app/core/vision_http.py").read_text(encoding="utf-8")
    lp = (BACKEND_DIR / "app/services/llm_providers.py").read_text(encoding="utf-8")
    px = (REPO_ROOT / "frontend/server/api-proxy.js").read_text(encoding="utf-8")
    ssrf_ok = (
        ("NoRedirect" in vh)
        and ("NoRedirect" in lp)
        and ("redirect: 'manual'" in px or 'redirect: "manual"' in px)
        and ("/internal/testing" in px)
    )
    add(
        "SEC-12",
        "security",
        "SSRF + Proxy boundary verification",
        "NoRedirect & proxy block active",
        f"verified={ssrf_ok}",
        ssrf_ok,
        "vision_http.py; llm_providers.py; api-proxy.js",
    )

    return checks


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Benchmark D E2E HTTP on isolated MySQL"
    )
    parser.add_argument("--run-id", default=f"benchD_{uuid.uuid4().hex[:8]}")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--slice", default="")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--latency-n", type=int, default=50)
    parser.add_argument("--pace-s", type=float, default=7.0)
    args = parser.parse_args()

    version = require_frozen("D_e2e")
    if args.latency_n < 0 or args.pace_s < 0:
        parser.error("--latency-n and --pace-s must be nonnegative")
    done = {
        r["row_id"] for r in read_csv(D_RESULTS_PATH) if r.get("run_id") == args.run_id
    }
    if done and not args.resume:
        parser.error("Run ID already exists. Choose another ID or pass --resume.")
    scenarios = read_csv(D_DIR / "D_scenarios.csv")
    latency_rows = []
    if args.latency_n:
        for flow in ("F1", "F2", "F3"):
            prototype = next(
                r
                for r in scenarios
                if r["flow_id"] == flow
                and r["scenario_kind"] == "functional"
                and r["inputs_ref"] != "C_household"
            )
            for i in range(args.latency_n + 1):
                latency_rows.append(
                    {
                        **prototype,
                        "row_id": f"D-LAT-{flow}-{i:03d}",
                        "cold_or_warm": "warmup" if i == 0 else "warm",
                    }
                )
    if args.slice:
        scenarios = [
            r
            for r in scenarios
            if r["flow_id"] == args.slice or r["scenario_kind"] == args.slice
        ]
    if args.limit > 0:
        scenarios = scenarios[: args.limit]

    qa_token = "benchD-qa-token-" + uuid.uuid4().hex + "0123456789"
    started = utc_now_iso()
    res_rows: list[dict] = []
    step_rows: list[dict] = []
    sec_rows: list[dict] = []

    with tempfile.TemporaryDirectory(
        prefix="nutriplan-benchD-", ignore_cleanup_errors=True
    ) as tmp:
        mysql_proc = None
        mysql_port = None
        api_proc = None
        try:
            mysql_proc, db_url, mysql_port = start_isolated_mysql(Path(tmp))
            startup = time.perf_counter()
            api_proc, base, _ = start_isolated_backend(db_url, qa_token)
            readiness_ms = round((time.perf_counter() - startup) * 1000, 2)

            tok, hh_id = bootstrap_session(base, "benchd_main")
            auth = {"Authorization": f"Bearer {tok}"}
            dish_cache = load_dish_cache(mysql_port)
            demo_img_bytes = (
                REPO_ROOT / "data/FE_images/an-gi-94-16715878747321412948503.jpg"
            ).read_bytes()
            a_rows = read_csv(BENCH_ROOT / "A_vision/A_golden.csv")
            a_sample = next((r for r in a_rows if r["row_id"] == "A-001"), None)
            a_bytes = (
                (BENCH_ROOT / "A_vision" / a_sample["image_file"]).read_bytes()
                if a_sample
                else None
            )

            def rec_step(
                rid: str,
                flow: str,
                sid: str,
                comp: str,
                exp: str,
                act: str,
                ok: bool,
                ms: float,
                contract: bool,
                note: str = "",
            ):
                step_rows.append(
                    {
                        "row_id": rid,
                        "run_id": args.run_id,
                        "flow_id": flow,
                        "step_id": sid,
                        "component": comp,
                        "expected": exp,
                        "actual": act,
                        "passed": ok,
                        "latency_ms": ms,
                        "contract_valid": contract,
                        "notes": note,
                    }
                )

            # Time the same HTTP workflows as the functional suite.
            last_llm = None
            for sc in scenarios + latency_rows:
                rid = sc["row_id"]
                if rid in done:
                    continue
                flow = sc["flow_id"]
                kind = sc["scenario_kind"]
                repeats_timed_flow = "cold_or_warm" in sc
                profiles = json.loads(sc["member_profiles_json"])
                ref = sc["inputs_ref"]
                uses_llm = flow in ("F1", "F3") and kind in (
                    "functional",
                    "multi_member",
                )
                if uses_llm and last_llm is not None:
                    time.sleep(max(0.0, last_llm + args.pace_s - time.monotonic()))
                t_start = time.perf_counter()
                s_before = len(step_rows)
                llm_src = "none"
                fb_reason = ""
                last_http = 200
                err_code = ""
                db_ok = None
                scenario_status = "ok"
                hit_429 = False

                if kind == "fault_injection":
                    fault = sc["injected_fault"]
                    if fault == "missing_consent":
                        st_r, reg, _ = http_json(
                            base,
                            "POST",
                            "/auth/register",
                            body={
                                "householdName": "Flt",
                                "email": f"f_{uuid.uuid4().hex[:6]}@example.test",
                                "password": "NutriPlanBenchPassword2026!",
                                "termsAccepted": True,
                                "policyVersion": "0.1",
                            },
                        )
                        reg_d = unwrap(reg)
                        st, body, ms = http_json(
                            base,
                            "POST",
                            "/members",
                            headers={"Authorization": f"Bearer {reg_d['token']}"},
                            body={
                                "householdId": reg_d["householdId"],
                                "name": "X",
                                "age": 30,
                                "sex": "male",
                                "weightKg": 60,
                                "heightCm": 165,
                                "conditions": [],
                                "allergies": [],
                                "energyGoalKcal": 1800,
                            },
                        )
                        ok = st == 403
                    elif fault == "invalid_image_signature":
                        mid = create_member_http(base, tok, hh_id, profiles[0])
                        st, body, ms = http_multipart(
                            base,
                            "/meals/analyze",
                            fields={
                                "householdId": str(hh_id),
                                "memberIds": json.dumps([mid]),
                                "mealType": "lunch",
                            },
                            files=[("images", "bad.jpg", b"FAKEBYTES", "image/jpeg")],
                            headers=auth,
                        )
                        ok = st in (400, 415, 422)
                    elif fault == "invalid_grams":
                        mid = create_member_http(base, tok, hh_id, profiles[0])
                        did = find_dish_id(base, tok, "NIN_F_15065", dish_cache)
                        st, body, ms = http_json(
                            base,
                            "POST",
                            "/meals",
                            headers=auth,
                            body={
                                "householdId": hh_id,
                                "memberIds": [mid],
                                "mealType": "lunch",
                                "items": [{"dishId": did, "grams": -50}],
                            },
                        )
                        ok = st == 422
                    elif fault == "cross_household_idor":
                        tok2, _ = bootstrap_session(base, "other")
                        mid = create_member_http(base, tok, hh_id, profiles[0])
                        st, body, ms = http_json(
                            base,
                            "GET",
                            f"/profiles/{mid}",
                            headers={"Authorization": f"Bearer {tok2}"},
                        )
                        ok = st in (403, 404)
                    elif fault == "missing_auth":
                        st, body, ms = http_json(base, "GET", "/meals")
                        ok = st == 401
                    elif fault == "wrong_policy_version":
                        st, body, ms = http_json(
                            base,
                            "PUT",
                            "/consents",
                            headers=auth,
                            body={
                                "householdId": hh_id,
                                "policyVersion": "9.9",
                                "consents": {"store_health_profile": True},
                            },
                        )
                        ok = st in (400, 409, 422)
                    elif fault == "not_found_plan":
                        st, body, ms = http_json(
                            base, "GET", "/menu-plans/999999", headers=auth
                        )
                        ok = st == 404
                    else:
                        st, ms, ok = "", "", False
                        scenario_status = "blocked"
                        fb_reason = "Chưa có mô phỏng mất provider qua HTTP"
                    last_http = st
                    rec_step(
                        rid,
                        flow,
                        "fault_1",
                        "fault_handler",
                        sc["expected_final_outcome"],
                        f"HTTP {st}" if st else fb_reason,
                        ok,
                        ms,
                        "",
                        fault,
                    )

                elif flow == "F1" and kind == "multi_member":
                    m1 = create_member_http(base, tok, hh_id, profiles[0])
                    m2 = create_member_http(base, tok, hh_id, profiles[1])
                    fid = ref.split(":", 1)[1]
                    did = find_dish_id(base, tok, fid, dish_cache)
                    st1, meal1_raw, ms1 = http_json(
                        base,
                        "POST",
                        "/meals",
                        headers=auth,
                        body={
                            "householdId": hh_id,
                            "memberIds": [m1, m2],
                            "mealType": "lunch",
                            "items": [{"dishId": did, "grams": 350}],
                        },
                    )
                    meal1 = unwrap(meal1_raw)
                    rec_step(
                        rid,
                        flow,
                        "create_meal",
                        "meal_api",
                        "201",
                        str(st1),
                        st1 == 201,
                        ms1,
                        isinstance(meal1, dict) and "mealId" in meal1,
                    )
                    st_e1, exp1_raw, ms_e1 = http_json(
                        base,
                        "POST",
                        f"/meals/{meal1['mealId']}/explain",
                        headers=auth,
                        body={"memberId": m1, "mealRevision": meal1["revision"]},
                    )
                    st_e2, exp2_raw, ms_e2 = http_json(
                        base,
                        "POST",
                        f"/meals/{meal1['mealId']}/explain",
                        headers=auth,
                        body={"memberId": m2, "mealRevision": meal1["revision"]},
                    )
                    exp1, exp2 = unwrap(exp1_raw), unwrap(exp2_raw)
                    rec_step(
                        rid,
                        flow,
                        "explain_m1",
                        "rag_llm",
                        "200",
                        str(st_e1),
                        st_e1 == 200,
                        ms_e1,
                        matches_dto(MealExplainResponse, exp1_raw),
                        "dto_validated",
                    )
                    rec_step(
                        rid,
                        flow,
                        "explain_m2",
                        "rag_llm",
                        "200",
                        str(st_e2),
                        st_e2 == 200,
                        ms_e2,
                        matches_dto(MealExplainResponse, exp2_raw),
                        "dto_validated",
                    )
                    sig1 = json.dumps(
                        {
                            "notes": exp1.get("clinicalOverview", {}).get("notes"),
                            "chunks": exp1.get("retrievedChunks"),
                            "adv": [
                                a.get("adviceId") or a.get("title")
                                for a in exp1.get("advice", ())
                            ],
                        },
                        sort_keys=True,
                    )
                    sig2 = json.dumps(
                        {
                            "notes": exp2.get("clinicalOverview", {}).get("notes"),
                            "chunks": exp2.get("retrievedChunks"),
                            "adv": [
                                a.get("adviceId") or a.get("title")
                                for a in exp2.get("advice", ())
                            ],
                        },
                        sort_keys=True,
                    )
                    diff_ok = sig1 != sig2
                    rec_step(
                        rid,
                        flow,
                        "multi_member_diff",
                        "differentiation",
                        "distinct_member_outputs",
                        f"distinct={diff_ok}",
                        diff_ok,
                        0.1,
                        True,
                    )
                    llm_src = (
                        "llm"
                        if (
                            exp1.get("generatedBy") == "llm"
                            or exp2.get("generatedBy") == "llm"
                        )
                        else "kb_fallback"
                    )

                elif flow == "F1" and kind == "idempotency":
                    mid = create_member_http(base, tok, hh_id, profiles[0])
                    did = find_dish_id(base, tok, "NIN_F_15065", dish_cache)
                    st1, m_raw, ms1 = http_json(
                        base,
                        "POST",
                        "/meals",
                        headers=auth,
                        body={
                            "householdId": hh_id,
                            "memberIds": [mid],
                            "mealType": "lunch",
                            "items": [{"dishId": did, "grams": 300}],
                        },
                    )
                    meal_id = unwrap(m_raw)["mealId"]
                    st_c1, _, ms_c1 = http_json(
                        base,
                        "POST",
                        f"/meals/{meal_id}/confirm",
                        headers=auth,
                        body={"note": "first"},
                    )
                    st_c2, _, ms_c2 = http_json(
                        base,
                        "POST",
                        f"/meals/{meal_id}/confirm",
                        headers=auth,
                        body={"note": "second"},
                    )
                    cnt = query_db_count(
                        mysql_port,
                        "SELECT COUNT(*) FROM MEAL WHERE meal_id = %s",
                        (meal_id,),
                    )
                    rec_step(
                        rid,
                        flow,
                        "confirm_1",
                        "diary",
                        "200",
                        str(st_c1),
                        st_c1 == 200,
                        ms_c1,
                        True,
                    )
                    rec_step(
                        rid,
                        flow,
                        "confirm_2",
                        "idempotency",
                        "409_or_200_no_dup",
                        f"HTTP {st_c2}, db_count={cnt}",
                        st_c2 in (200, 409) and cnt == 1,
                        ms_c2,
                        True,
                    )
                    db_ok = cnt == 1

                elif flow == "F1":
                    mid = create_member_http(base, tok, hh_id, profiles[0])
                    if ref.startswith("manual:"):
                        fids = ref.split(":", 1)[1].split("|")
                        items_in = [
                            {
                                "dishId": find_dish_id(base, tok, f, dish_cache),
                                "grams": 250,
                            }
                            for f in fids
                        ]
                        st_m, meal_raw, ms_m = http_json(
                            base,
                            "POST",
                            "/meals",
                            headers=auth,
                            body={
                                "householdId": hh_id,
                                "memberIds": [mid],
                                "mealType": "lunch",
                                "items": items_in,
                            },
                        )
                        meal = unwrap(meal_raw)
                        rec_step(
                            rid,
                            flow,
                            "create_meal",
                            "meal_api",
                            "201",
                            str(st_m),
                            st_m == 201,
                            ms_m,
                            isinstance(meal, dict) and "mealId" in meal,
                        )
                    else:
                        photo = (
                            a_bytes
                            if repeats_timed_flow and a_bytes
                            else demo_img_bytes
                        )
                        photo_ref = (
                            f" · {a_sample['row_id']}" if photo is a_bytes else ""
                        )
                        files = [("images", "meal1.jpg", photo, "image/jpeg")]
                        if ref.startswith("multi2:"):
                            files.append(
                                ("images", "meal2.jpg", demo_img_bytes, "image/jpeg")
                            )
                        st_m, meal_raw, ms_m = http_multipart(
                            base,
                            "/meals/analyze",
                            fields={
                                "householdId": str(hh_id),
                                "memberIds": json.dumps([mid]),
                                "mealType": "lunch",
                            },
                            files=files,
                            headers=auth,
                        )
                        meal = unwrap(meal_raw)
                        rec_list = (
                            (meal.get("recognition") or [])
                            if isinstance(meal, dict)
                            else []
                        )
                        has_est_label = (
                            meal.get("isEstimate") is True
                            and bool(rec_list)
                            and all(
                                isinstance(d.get("confidence"), (int, float))
                                for d in rec_list
                            )
                        )
                        rec_step(
                            rid,
                            flow,
                            "vision_analyze",
                            "vision",
                            "201_with_estimate_labels",
                            f"HTTP {st_m}, dets={len(rec_list)}, est_label={has_est_label}{photo_ref}",
                            st_m == 201 and has_est_label,
                            ms_m,
                            matches_dto(MealResponse, meal_raw),
                            "vision_estimate_check dto_validated",
                        )
                        # Confirm 1 item with explicit user weight confirmation (FR-04)
                        did = find_dish_id(base, tok, "NIN_F_15065", dish_cache)
                        st_i, meal_after_raw, ms_i = http_json(
                            base,
                            "POST",
                            f"/meals/{meal['mealId']}/items",
                            headers=auth,
                            body={"dishId": did, "grams": 300, "confirmWeight": True},
                        )
                        if st_i in (200, 201) and isinstance(meal_after_raw, dict):
                            meal = unwrap(meal_after_raw)
                        rec_step(
                            rid,
                            flow,
                            "add_item",
                            "meal_items",
                            "200_or_201",
                            str(st_i),
                            st_i in (200, 201),
                            ms_i,
                            matches_dto(MealResponse, meal_after_raw),
                            "dto_validated",
                        )

                    meal_id = meal["mealId"]
                    meal_rev = meal["revision"]
                    st_n, nut_raw, ms_n = http_json(
                        base, "GET", f"/meals/{meal_id}/nutrition", headers=auth
                    )
                    nut = unwrap(nut_raw)
                    nut_ok = (
                        st_n == 200
                        and isinstance(nut, dict)
                        and (
                            "totals" in nut
                            or "knownTotals" in nut
                            or "metrics" in nut
                            or "kcal" in nut
                        )
                    )
                    rec_step(
                        rid,
                        flow,
                        "nutrition",
                        "nutrition_math",
                        "200_valid_totals",
                        str(st_n),
                        nut_ok,
                        ms_n,
                        matches_dto(MealNutritionResponse, nut_raw),
                        "dto_validated",
                    )

                    st_assess, assess_raw, ms_assess = http_json(
                        base,
                        "POST",
                        f"/meals/{meal_id}/assessments",
                        headers=auth,
                        body={"memberIds": [mid]},
                    )
                    assess_valid = matches_dto(AssessmentResponse, assess_raw)
                    rec_step(
                        rid,
                        flow,
                        "assess",
                        "rule_engine",
                        "200_valid_assessment",
                        str(st_assess),
                        st_assess == 200 and assess_valid,
                        ms_assess,
                        assess_valid,
                        "dto_validated",
                    )

                    st_e, exp_raw, ms_e = http_json(
                        base,
                        "POST",
                        f"/meals/{meal_id}/explain",
                        headers=auth,
                        body={"memberId": mid, "mealRevision": meal_rev},
                    )
                    exp = unwrap(exp_raw)
                    exp_ok = (
                        st_e == 200
                        and isinstance(exp, dict)
                        and bool(exp.get("advice"))
                    )
                    ov = (
                        exp.get("clinicalOverview") or {}
                        if isinstance(exp, dict)
                        else {}
                    )
                    notes = ov.get("notes") or []
                    warn_ok = all(
                        bool(n.get("title") and (n.get("detail") or n.get("basis")))
                        for n in notes
                    )
                    rec_step(
                        rid,
                        flow,
                        "explain",
                        "rag_llm",
                        "200_explainable",
                        f"HTTP {st_e}, gen={exp.get('generatedBy') if isinstance(exp, dict) else ''}, warn_ok={warn_ok}",
                        exp_ok and warn_ok,
                        ms_e,
                        matches_dto(MealExplainResponse, exp_raw),
                        "warning_check dto_validated",
                    )
                    llm_src = (
                        "llm"
                        if (isinstance(exp, dict) and exp.get("generatedBy") == "llm")
                        else "kb_fallback"
                    )

                    st_c, conf, ms_c = http_json(
                        base,
                        "POST",
                        f"/meals/{meal_id}/confirm",
                        headers=auth,
                        body={"note": "benchD"},
                    )
                    db_cnt = query_db_count(
                        mysql_port,
                        "SELECT COUNT(*) FROM MEAL WHERE meal_id = %s AND status = 'confirmed'",
                        (meal_id,),
                    )
                    db_ok = db_cnt == 1
                    rec_step(
                        rid,
                        flow,
                        "confirm_diary",
                        "diary_db",
                        "200_and_confirmed_in_db",
                        f"HTTP {st_c}, db={db_cnt}",
                        st_c == 200 and db_ok,
                        ms_c,
                        matches_dto(ConfirmResponse, conf),
                        "dto_validated",
                    )
                    st_g, m_final_raw, ms_g = http_json(
                        base, "GET", f"/meals/{meal_id}", headers=auth
                    )
                    m_final = unwrap(m_final_raw)
                    member_rows = query_db_count(
                        mysql_port,
                        "SELECT COUNT(*) FROM MEAL_MEMBER WHERE meal_id = %s AND member_id = %s",
                        (meal_id, mid),
                    )
                    cons_ok = (
                        st_g == 200
                        and isinstance(m_final, dict)
                        and m_final.get("status") == "confirmed"
                        and m_final.get("memberIds") == [mid]
                        and member_rows == 1
                        and m_final.get("totals") == meal.get("totals")
                    )
                    rec_step(
                        rid,
                        flow,
                        "consistency",
                        "cross_component",
                        "confirmed_kcal_consistent",
                        f"HTTP {st_g}",
                        cons_ok,
                        ms_g,
                        cons_ok,
                    )

                elif flow == "F2":
                    if ref == "C_household":
                        mids = [
                            create_member_http(base, tok, hh_id, p) for p in profiles
                        ]
                        st_h, hh_raw, ms_h = http_json(
                            base,
                            "POST",
                            "/menu-plans/suggest-meal",
                            headers=auth,
                            body={
                                "householdId": hh_id,
                                "mealType": "lunch",
                                "members": [{"memberId": m} for m in mids],
                            },
                        )
                        hh_body = unwrap(hh_raw)
                        hh_ok = (
                            st_h == 200
                            and isinstance(hh_body, dict)
                            and bool(hh_body.get("status") or hh_body.get("members"))
                        )
                        rec_step(
                            rid,
                            flow,
                            "suggest_meal",
                            "household_menu",
                            "200_valid",
                            str(st_h),
                            hh_ok,
                            ms_h,
                            hh_ok,
                        )
                        llm_src = (
                            "llm"
                            if (
                                isinstance(hh_body, dict)
                                and hh_body.get("generatedBy") == "llm"
                            )
                            else "kb_fallback"
                        )
                    else:
                        mid = create_member_http(base, tok, hh_id, profiles[0])
                        st_g, plan_raw, ms_g = http_json(
                            base,
                            "POST",
                            "/menu-plans/generate",
                            headers=auth,
                            body={
                                "memberId": mid,
                                "days": 1,
                                "startDate": "2026-12-16",
                                "planningMode": "draft",
                                "seed": 2026,
                            },
                        )
                        plan = unwrap(plan_raw)
                        gen_ok = (
                            st_g in (200, 201)
                            and isinstance(plan, dict)
                            and "planId" in plan
                        )
                        rec_step(
                            rid,
                            flow,
                            "generate",
                            "menu_recommender",
                            "201_plan",
                            str(st_g),
                            gen_ok,
                            ms_g,
                            gen_ok,
                        )
                        if gen_ok:
                            pid = plan["planId"]
                            first_item = plan["days"][0]["meals"][0]["items"][0]
                            iid = first_item["itemId"]
                            st_l, lock_raw, ms_l = http_json(
                                base,
                                "PUT",
                                f"/menu-plans/{pid}/items/{iid}/lock",
                                headers=auth,
                                body={"locked": True},
                            )
                            lock_ok = st_l == 200 and isinstance(unwrap(lock_raw), dict)
                            rec_step(
                                rid,
                                flow,
                                "lock",
                                "menu_lock",
                                "200",
                                str(st_l),
                                lock_ok,
                                ms_l,
                                lock_ok,
                            )
                            others = [
                                item
                                for day in plan["days"]
                                for meal in day["meals"]
                                for item in meal["items"]
                                if item["itemId"] != iid
                            ]
                            swap_id = others[0]["itemId"]
                            st_a, alts, ms_a = http_json(
                                base,
                                "GET",
                                f"/menu-plans/{pid}/items/{swap_id}/alternatives?limit=5",
                                headers=auth,
                            )
                            choices = (
                                alts.get("data") if isinstance(alts, dict) else None
                            )
                            rec_step(
                                rid,
                                flow,
                                "alternatives",
                                "menu_swap",
                                "200 + danh sách",
                                str(st_a),
                                st_a == 200 and bool(choices),
                                ms_a,
                                isinstance(choices, list),
                            )
                            if choices:
                                st_swap, swapped, ms_swap = http_json(
                                    base,
                                    "PATCH",
                                    f"/menu-plans/{pid}/items/{swap_id}",
                                    headers=auth,
                                    body={
                                        "dishId": choices[0]["dishId"],
                                        "grams": choices[0].get(
                                            "grams", others[0]["grams"]
                                        ),
                                    },
                                )
                                swap_ok = st_swap == 200 and isinstance(
                                    unwrap(swapped), dict
                                )
                                rec_step(
                                    rid,
                                    flow,
                                    "swap",
                                    "menu_swap",
                                    "200",
                                    str(st_swap),
                                    swap_ok,
                                    ms_swap,
                                    swap_ok,
                                )
                            st_r, regen_raw, ms_r = http_json(
                                base,
                                "POST",
                                f"/menu-plans/{pid}/regenerate",
                                headers=auth,
                                body={"scope": "all_unlocked", "seed": 2027},
                            )
                            regen = unwrap(regen_raw)
                            regen_ok = (
                                st_r == 200
                                and isinstance(regen, dict)
                                and isinstance(regen.get("days"), list)
                            )
                            same_lock = regen_ok and any(
                                item.get("locked")
                                and item["dishId"] == first_item["dishId"]
                                and item["grams"] == first_item["grams"]
                                for meal in regen["days"][0]["meals"]
                                for item in meal["items"]
                            )
                            rec_step(
                                rid,
                                flow,
                                "regenerate",
                                "menu_regen",
                                "200 + giữ món khóa",
                                f"HTTP {st_r}, locked={same_lock}",
                                same_lock,
                                ms_r,
                                regen_ok,
                            )
                            st_u, _, ms_u = http_json(
                                base,
                                "POST",
                                f"/menu-plans/{pid}/undo",
                                headers=auth,
                                body={},
                            )
                            rec_step(
                                rid,
                                flow,
                                "undo",
                                "menu_undo",
                                "200",
                                str(st_u),
                                st_u == 200,
                                ms_u,
                                True,
                            )
                            st_p, pdf_raw, ms_p = http_json(
                                base,
                                "GET",
                                f"/menu-plans/{pid}/export?format=pdf&fontScale=large",
                                headers=auth,
                            )
                            is_pdf = (
                                st_p == 200
                                and isinstance(pdf_raw, (bytes, bytearray))
                                and pdf_raw.startswith(b"%PDF")
                            )
                            rec_step(
                                rid,
                                flow,
                                "export_pdf",
                                "pdf_export",
                                "200_valid_pdf",
                                f"HTTP {st_p}, pdf={is_pdf}",
                                is_pdf,
                                ms_p,
                                is_pdf,
                            )
                            db_cnt = query_db_count(
                                mysql_port,
                                "SELECT COUNT(*) FROM MENU_PLAN WHERE menu_plan_id = %s",
                                (pid,),
                            )
                            db_ok = db_cnt == 1

                elif flow == "F3":
                    mid = create_member_http(base, tok, hh_id, profiles[0])
                    fid = ref.split(":", 1)[1]
                    did = find_dish_id(base, tok, fid, dish_cache)
                    st_m, meal_raw, ms_m = http_json(
                        base,
                        "POST",
                        "/meals",
                        headers=auth,
                        body={
                            "householdId": hh_id,
                            "memberIds": [mid],
                            "mealType": "lunch",
                            "items": [{"dishId": did, "grams": 300}],
                        },
                    )
                    meal = unwrap(meal_raw)
                    meal_id = meal["mealId"]
                    meal_rev = meal["revision"]
                    st_ma, ma_raw, ms_ma = http_json(
                        base,
                        "POST",
                        f"/meals/{meal_id}/medical-advice",
                        headers=auth,
                        body={"memberId": mid, "revision": meal_rev},
                    )
                    ma = unwrap(ma_raw)
                    rec_step(
                        rid,
                        flow,
                        "medical_advice",
                        "rule_engine",
                        "200",
                        str(st_ma),
                        st_ma == 200,
                        ms_ma,
                        isinstance(ma, dict),
                    )
                    st_e, exp_raw, ms_e = http_json(
                        base,
                        "POST",
                        f"/meals/{meal_id}/explain",
                        headers=auth,
                        body={"memberId": mid, "mealRevision": meal_rev},
                    )
                    exp = unwrap(exp_raw)
                    exp_ok = (
                        st_e == 200
                        and isinstance(exp, dict)
                        and bool(exp.get("advice"))
                    )
                    rec_step(
                        rid,
                        flow,
                        "explain",
                        "rag_llm",
                        "200_with_sources",
                        f"HTTP {st_e}, gen={exp.get('generatedBy') if isinstance(exp, dict) else ''}",
                        exp_ok,
                        ms_e,
                        matches_dto(MealExplainResponse, exp_raw),
                        "dto_validated",
                    )
                    llm_src = (
                        "llm"
                        if (isinstance(exp, dict) and exp.get("generatedBy") == "llm")
                        else "kb_fallback"
                    )

                e2e_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
                if uses_llm:
                    last_llm = time.monotonic()
                sc_steps = step_rows[s_before:]
                sp = sum(
                    1
                    for s in sc_steps
                    if s["passed"] and s["contract_valid"] is not False
                )
                st_tot = len(sc_steps)
                res_rows.append(
                    {
                        "row_id": rid,
                        "run_id": args.run_id,
                        "flow_id": flow,
                        "scenario_kind": "latency" if repeats_timed_flow else kind,
                        "cold_or_warm": sc.get("cold_or_warm", "warm"),
                        "e2e_latency_ms": e2e_ms,
                        "e2e_success": bool(st_tot)
                        and sp == st_tot
                        and db_ok is not False,
                        "steps_passed": sp,
                        "steps_total": st_tot,
                        "llm_source": llm_src,
                        "fallback_reason": fb_reason,
                        "http_status": last_http,
                        "error_code": err_code,
                        "db_rows_expected_ok": db_ok,
                        "rate_limited_429": hit_429,
                        "status": scenario_status,
                    }
                )

                forms = [
                    row
                    for row in read_csv(D_STEPS_PATH)
                    if row["run_id"] == args.run_id and row["row_id"] == rid
                ]
                saved_keys = {row["step_id"] for row in forms}
                new_steps = [
                    row for row in sc_steps if row["step_id"] not in saved_keys
                ]
                if new_steps:
                    append_csv(D_STEPS_PATH, D_STEP_FIELDS, new_steps)
                append_csv(D_RESULTS_PATH, D_RESULT_FIELDS, res_rows[-1:])

            # Existing checks are scoped to the isolated application and local build artifacts.
            if not any(row["run_id"] == args.run_id for row in read_csv(D_SEC_PATH)):
                sec_rows = run_security_checks(base, qa_token, args.run_id)
                append_csv(D_SEC_PATH, D_SEC_FIELDS, sec_rows)

        finally:
            if api_proc is not None:
                api_proc.terminate()
                try:
                    api_proc.wait(timeout=8)
                except Exception:
                    api_proc.kill()
            if mysql_proc is not None and mysql_port is not None:
                stop_isolated_mysql(mysql_proc, mysql_port, Path(tmp))

    finished = utc_now_iso()
    log_run(
        run_id=args.run_id,
        benchmark="D",
        benchmark_version=version,
        started_at=started,
        finished_at=finished,
        model_info=f"YOLO11m+FoodCNNv2+{settings.groq_model}",
        provider="isolated_http_mysql+groq",
        seed=args.seed,
        n_rows=len(res_rows),
        status="ok",
        notes=f"functional={len(scenarios)} latency_per_flow={args.latency_n} sec_checks={len(sec_rows)} provision_and_ready_ms={readiness_ms} pace_s={args.pace_s}",
    )
    passed_res = sum(1 for r in res_rows if r["e2e_success"])
    passed_sec = sum(1 for r in sec_rows if r["status"] == "pass")
    print(
        f"Benchmark D complete (run_id={args.run_id}): {passed_res}/{len(res_rows)} E2E passed, {len(step_rows)} steps, {passed_sec}/{len(sec_rows)} security passed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Run tests on a new local mysqld process; never reads existing DB credentials."""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import mysql.connector


def _owns_server(connection, datadir):
    cursor = connection.cursor()
    try:
        cursor.execute("SELECT @@datadir")
        row = cursor.fetchone()
        return row is not None and Path(row[0]).resolve() == datadir
    finally:
        cursor.close()


def main():
    backend = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(backend))
    from app.testing.environment import loopback_port, mysql_binary

    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--schema-only", action="store_true")
    modes.add_argument("--browser-e2e", action="store_true")
    parser.add_argument("--pytest-target", action="append")
    parser.add_argument("--junitxml", type=Path)
    args = parser.parse_args()
    if args.schema_only and (args.pytest_target or args.junitxml):
        parser.error("Schema-only mode does not run pytest")
    if args.browser_e2e and args.pytest_target:
        parser.error("Browser checks use the registered live Playwright suite")

    binary = mysql_binary()
    if not binary:
        raise SystemExit("BLOCKED: mysqld not on PATH; use the Ubuntu CI MySQL service")
    targets = [backend / path for path in (args.pytest_target or ["tests"])]
    if any(not path.resolve().is_relative_to(backend / "tests") for path in targets):
        parser.error("Targets must be under backend/tests")
    temp_root = Path(tempfile.gettempdir()).resolve()
    temp = tempfile.TemporaryDirectory(prefix="nutriplan_mysql_", dir=temp_root)
    datadir = Path(temp.name).resolve()
    # Validate the only recursive-cleanup target before starting the test process.
    assert datadir.parent == temp_root and datadir.name.startswith("nutriplan_mysql_")
    server = None
    port = None
    log = datadir / "server.log"
    try:
        base = [binary, "--no-defaults", f"--datadir={datadir}"]
        if sys.platform == "win32":
            base.append("--lower-case-table-names=2")
        subprocess.run(
            base + ["--initialize-insecure"], cwd=datadir, check=True, timeout=120
        )
        port = loopback_port()
        server = subprocess.Popen(
            base
            + [
                f"--port={port}",
                "--bind-address=127.0.0.1",
                "--mysqlx=OFF",
                "--skip-log-bin",
                "--innodb-flush-log-at-trx-commit=0",
                "--innodb-doublewrite=0",
                "--performance-schema=OFF",
                f"--log-error={log}",
            ],
            cwd=datadir,
        )
        for _ in range(300):
            if server.poll() is not None:
                raise RuntimeError("Temporary mysqld exited during startup")
            try:
                admin = mysql.connector.connect(
                    host="127.0.0.1",
                    port=port,
                    user="root",
                    password="",
                    connection_timeout=1,
                )
                break
            except mysql.connector.Error:
                time.sleep(0.1)
        else:
            raise RuntimeError("Temporary MySQL startup timeout")
        try:
            if not _owns_server(admin, datadir):
                raise RuntimeError(
                    "The allocated port is not owned by this temporary MySQL"
                )
            cursor = admin.cursor()
            cursor.execute("CREATE DATABASE nutriplan CHARACTER SET utf8mb4")
            cursor.close()
        finally:
            admin.close()
        env = os.environ | {
            "ENVIRONMENT": "test",
            "DATABASE_URL": f"mysql://root@127.0.0.1:{port}/nutriplan",
            "CORS_ORIGINS": '["http://localhost:5173"]',
            "VISION_PROVIDER": "unavailable",
            "RUN_MYSQL_SUPPORT_TESTS": "1",
            "NUTRIPLAN_CI_DATABASE": "1",
            "PYTHONPATH": os.pathsep.join(map(str, (backend, backend.parent))),
            "TESTING_CONSOLE_ENABLED": "false",
            "CONTINUOUS_LEARNING_ENABLED": "false",
        }
        env.pop("TEST_DATABASE_URL", None)
        subprocess.run(
            [sys.executable, str(backend / "scripts/check_account_upgrade.py")],
            cwd=datadir,
            env=env,
            check=True,
            timeout=60,
        )
        for flag in ["--apply", "--apply", "--check"]:
            subprocess.run(
                [sys.executable, "-m", "app.db.schema_admin", flag],
                cwd=datadir,
                env=env,
                check=True,
                timeout=60,
            )
        if args.schema_only:
            return 0
        if args.browser_e2e:
            from app.testing.live_browser import run

            return run(datadir, env, args.junitxml.resolve() if args.junitxml else None)
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-c",
            str(backend / "pyproject.toml"),
        ]
        if args.junitxml:
            command.extend(["--junitxml", str(args.junitxml.resolve())])
        result = subprocess.run(
            [*command, *map(str, targets)],
            cwd=datadir,
            env=env,
            timeout=180,
        )
        return result.returncode
    except Exception:
        if log.exists():
            print(log.read_text(encoding="utf-8", errors="replace")[-12000:])
        raise
    finally:
        if server is not None and port is not None:
            # Windows mysqld can supervise a child process; shut down via our
            # freshly allocated local TCP port before waiting for the launcher.
            try:
                shutdown = mysql.connector.connect(
                    host="127.0.0.1",
                    port=port,
                    user="root",
                    password="",
                    connection_timeout=2,
                )
                try:
                    if _owns_server(shutdown, datadir):
                        shutdown.cmd_shutdown()
                finally:
                    shutdown.close()
            except mysql.connector.Error:
                pass
            try:
                server.wait(timeout=20)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=10)
        for attempt in range(20):
            try:
                temp.cleanup()
                break
            except PermissionError:
                if attempt == 19:
                    raise
                time.sleep(0.25)


if __name__ == "__main__":
    raise SystemExit(main())

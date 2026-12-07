"""Unit tests for CI gates; these do not prove Linux or MySQL availability."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from capture_ci_environment import candidate_constraints  # noqa: E402
from check_ci_database import verify_database  # noqa: E402
from smoke_ci_image import verify_responses  # noqa: E402


class Database:
    def __init__(self, version="8.4.8", table_case=0, lowercase=False):
        self.version = version
        self.table_case = table_case
        self.lowercase = lowercase

    def execute(self, query):
        from app.db.schema_admin import schema_statements

        if "VERSION()" in query:
            self.rows = [{"version": self.version, "table_case": self.table_case}]
        else:
            self.rows = [
                {"table_name": table.lower() if self.lowercase else table}
                for table, _ in schema_statements()
            ]
        return self

    def fetchone(self):
        return self.rows[0]

    def fetchall(self):
        return self.rows


def test_database_gate_requires_actual_version_and_case_sensitive_uppercase_tables():
    assert "ACCOUNT" in verify_database(Database(), "8.4")["tables"]
    for database in (
        Database(version="9.4.0"),
        Database(table_case=2),
        Database(lowercase=True),
    ):
        with pytest.raises(RuntimeError):
            verify_database(database, "8.4")


def test_constraints_candidate_excludes_local_project_and_build_tooling():
    result = candidate_constraints(
        {
            "meal_analysis_backend": "0.1.0",
            "pip": "25.3",
            "setuptools": "78.1.0",
            "wheel": "0.45.1",
            "fastapi": "0.115.0",
            "uvloop": "0.21.0",
        }
    )
    assert result == "fastapi==0.115.0\nuvloop==0.21.0\n"
    assert "@ file:" not in result


@pytest.mark.parametrize("ready", [True, False])
def test_image_probe_does_not_confuse_liveness_with_database_readiness(ready):
    def probe(path, method="GET", headers=None):
        if path in {"/docs", "/redoc", "/dev/seed-demo"}:
            return 404, {}, b"{}"
        cors = (
            {"access-control-allow-origin": "https://app.example.invalid"}
            if headers and headers.get("Origin") == "https://app.example.invalid"
            else {}
        )
        body = {
            "status": "unavailable",
            "provider": "unavailable",
            "services": {"db": "ok" if ready else "down"},
        }
        status = 503 if not ready and path in {"/health", "/health/ready"} else 200
        return status, cors, json.dumps(body).encode()

    verify_responses(probe, database_ready=ready)
    with pytest.raises(RuntimeError):
        verify_responses(probe, database_ready=not ready)

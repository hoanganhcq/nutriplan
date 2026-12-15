"""Unit tests for CI gates; these do not prove Linux or MySQL availability."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from capture_ci_environment import candidate_constraints  # noqa: E402
from check_account_upgrade import rehearse_upgrade  # noqa: E402
from check_ci_database import (
    require_disposable_database,  # noqa: E402
    verify_database,  # noqa: E402
)
from check_ci_image_assets import (  # noqa: E402
    verify_catalog,
    verify_package_data,
    verify_schema_assets,
)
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


def test_schema_assets_require_account_without_a_hardcoded_table_count(monkeypatch):
    import check_ci_image_assets as gate

    from app.db.schema_admin import schema_statements

    assert "ACCOUNT" in verify_schema_assets()
    statements = schema_statements()
    monkeypatch.setattr(
        gate, "schema_statements", lambda: statements + [("FUTURE", "")]
    )
    assert "FUTURE" in verify_schema_assets()
    monkeypatch.setattr(
        gate, "schema_statements", lambda: [s for s in statements if s[0] != "ACCOUNT"]
    )
    with pytest.raises(RuntimeError, match="Account table"):
        verify_schema_assets()


def test_installed_package_data_is_required_and_must_match_runtime(tmp_path):
    import app.db

    source = Path(app.db.__file__).parent
    target = tmp_path / "app" / "db"
    target.mkdir(parents=True)
    for name in ("schema.sql", "rules.seed.json"):
        (target / name).write_bytes((source / name).read_bytes())
    assert verify_package_data(tmp_path.joinpath) == ["schema.sql", "rules.seed.json"]
    (target / "schema.sql").write_text("stale schema", encoding="utf-8")
    with pytest.raises(RuntimeError, match="differs from runtime: schema.sql"):
        verify_package_data(tmp_path.joinpath)
    (target / "schema.sql").unlink()
    with pytest.raises(RuntimeError, match="Package data missing: app/db/schema.sql"):
        verify_package_data(tmp_path.joinpath)


def test_repository_relative_kb_remains_valid_and_catalog_size_is_enforced(monkeypatch):
    assert verify_catalog() >= 300
    monkeypatch.setattr(
        "check_ci_image_assets._catalog", lambda: (None, {"attributes": {}}, {}, {})
    )
    with pytest.raises(RuntimeError, match="expected at least 300 dishes, got 0"):
        verify_catalog()


@pytest.mark.parametrize(
    "url,enabled",
    [
        ("mysql://user:pass@railway.example/nutriplan", "1"),
        ("mysql://user:pass@127.0.0.1/existing", "1"),
        ("mysql://user:pass@127.0.0.1/nutriplan", "0"),
    ],
)
def test_upgrade_rehearsal_rejects_non_disposable_targets(monkeypatch, url, enabled):
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("NUTRIPLAN_CI_DATABASE", enabled)
    with pytest.raises(SystemExit, match="disposable CI MySQL"):
        require_disposable_database()


def test_upgrade_rehearsal_refuses_existing_tables_before_any_write():
    class ExistingDatabase:
        def execute(self, query):
            assert query.startswith("SELECT TABLE_NAME")
            return self

        def fetchall(self):
            return [{"TABLE_NAME": "HOUSEHOLD"}]

    with pytest.raises(RuntimeError, match="EMPTY disposable database"):
        rehearse_upgrade(ExistingDatabase())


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

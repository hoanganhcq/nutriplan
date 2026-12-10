"""Rehearse the exact standalone SQL in a UUID-named disposable local database."""

import os
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import pytest

from app.core.config import settings
from app.db.database import get_connection
from app.db.migrate_e2e import migrate
from app.repositories import meal_repository
from app.services import meal_service

pytestmark = pytest.mark.mysql_support


def test_reference_servings_sql_preserves_old_rows_and_backend_reads(monkeypatch):
    if os.getenv("RUN_MYSQL_SUPPORT_TESTS") != "1":
        pytest.skip("Requires an explicitly enabled disposable local MySQL")
    original = settings.database_url
    parsed = urlsplit(original)
    assert parsed.hostname in {"127.0.0.1", "localhost", "::1", "mysql"}
    name = "nutriplan_migration_" + uuid4().hex
    with get_connection() as admin:
        admin.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4")
    try:
        monkeypatch.setattr(
            settings, "database_url", parsed._replace(path=f"/{name}").geturl()
        )
        schema_dir = Path(__file__).parents[1] / "app/db"
        # The only schema delta from origin/main is this nullable column.
        old_schema = (
            (schema_dir / "schema.sql")
            .read_text(encoding="utf-8")
            .replace("    reference_servings DECIMAL(6,2),\n", "")
        )
        with get_connection() as db:
            for statement in old_schema.split(";"):
                if statement.strip():
                    db.execute(statement)
            db.execute("INSERT INTO SESSION (token_hash) VALUES ('migration-fixture')")
            db.execute("INSERT INTO HOUSEHOLD (session_id, name) VALUES (1, 'Fixture')")
            db.execute(
                "INSERT INTO FOOD_ITEM (name, kcal_per_100g) VALUES ('Fixture', 100)"
            )
            db.execute("INSERT INTO MEAL (household_id, eaten_at) VALUES (1, NOW())")
            db.execute(
                "INSERT INTO MEAL_ITEM (meal_id, food_id, confirmed_weight_g) "
                "VALUES (1, 1, 125)"
            )
            before = db.execute("SELECT * FROM MEAL_ITEM").fetchall()
            sql = (
                schema_dir / "migrations/20261209_llm_reference_servings.sql"
            ).read_text(encoding="utf-8")
            statement = "\n".join(
                line for line in sql.splitlines() if not line.startswith("--")
            )
            db.execute(statement)
            after = db.execute("SELECT * FROM MEAL_ITEM").fetchall()
            assert [
                {k: v for k, v in row.items() if k != "reference_servings"}
                for row in after
            ] == before
            assert after[0]["reference_servings"] is None
            old_item = meal_service._item(meal_repository.items(db, 1)[0])
            assert old_item["grams"] == 125 and old_item["nutrition"]["kcal"] == 125
            db.execute(
                "UPDATE MEAL_ITEM SET reference_servings = 1.25, "
                "confirmed_weight_g = NULL"
            )
            assert db.execute("SELECT reference_servings FROM MEAL_ITEM").fetchone()[
                "reference_servings"
            ] == Decimal("1.25")
            # The idempotent migration entry point must not add the column twice.
            assert migrate(db, dry_run=True) == []
            migrate(db)
    finally:
        monkeypatch.setattr(settings, "database_url", original)
        with get_connection() as admin:
            admin.execute(f"DROP DATABASE `{name}`")

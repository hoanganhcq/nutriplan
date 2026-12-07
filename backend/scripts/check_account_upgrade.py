"""Rehearse the pre-Account upgrade ONLY on an explicitly disposable, empty DB.

Never run against staging. The real operator entry point is schema_admin --check
then --apply. This script refuses any database that already contains tables.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from check_ci_database import require_disposable_database  # noqa: E402


def verify_account_constraints(db):
    indexes = db.execute(
        "SELECT INDEX_NAME AS name, COLUMN_NAME AS col, NON_UNIQUE AS non_unique "
        "FROM information_schema.STATISTICS "
        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'ACCOUNT'"
    ).fetchall()
    unique_columns = {
        row["col"]
        for row in indexes
        if not row["non_unique"]
        and sum(item["name"] == row["name"] for item in indexes) == 1
    }
    required = {"account_id", "household_id", "username", "email", "phone_number"}
    if not required <= unique_columns:
        raise RuntimeError(
            f"Missing Account unique indexes: {required - unique_columns}"
        )
    foreign_key = db.execute(
        "SELECT k.COLUMN_NAME AS col, k.REFERENCED_TABLE_NAME AS ref_table, "
        "k.REFERENCED_COLUMN_NAME AS ref_col, r.DELETE_RULE AS delete_rule "
        "FROM information_schema.KEY_COLUMN_USAGE k "
        "JOIN information_schema.REFERENTIAL_CONSTRAINTS r "
        "ON r.CONSTRAINT_SCHEMA = k.CONSTRAINT_SCHEMA "
        "AND r.TABLE_NAME = k.TABLE_NAME AND r.CONSTRAINT_NAME = k.CONSTRAINT_NAME "
        "WHERE k.TABLE_SCHEMA = DATABASE() AND k.TABLE_NAME = 'ACCOUNT' "
        "AND k.REFERENCED_TABLE_NAME IS NOT NULL"
    ).fetchall()
    if not any(
        row["col"] == "household_id"
        and row["ref_table"].upper() == "HOUSEHOLD"
        and row["ref_col"] == "household_id"
        and row["delete_rule"] == "CASCADE"
        for row in foreign_key
    ):
        raise RuntimeError(
            "Missing Account -> Household foreign key with ON DELETE CASCADE"
        )
    print("Account unique indexes and household foreign key verified", flush=True)


def rehearse_upgrade(db):
    from app.db.schema_admin import apply_schema, pending_operations, schema_statements

    if db.execute(
        "SELECT TABLE_NAME FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA = DATABASE()"
    ).fetchall():
        raise RuntimeError("Upgrade rehearsal requires an EMPTY disposable database")
    # Reproduce the exact Account delta from the previous release: no ACCOUNT
    # and no SESSION.expires_at. Other tables use the current baseline DDL.
    legacy = [(name, ddl) for name, ddl in schema_statements() if name != "ACCOUNT"]
    for name, ddl in legacy:
        if name == "SESSION":
            ddl = ddl.replace("    expires_at DATETIME NULL,\n", "")
        db.execute(ddl)
    sid = db.execute(
        "INSERT INTO SESSION (token_hash) VALUES (%s)", ("a" * 64,)
    ).lastrowid
    hid = db.execute(
        "INSERT INTO HOUSEHOLD (session_id, name) VALUES (%s, %s)",
        (sid, "Existing family – giữ nguyên"),
    ).lastrowid
    mid = db.execute(
        "INSERT INTO MEMBER (household_id, full_name) VALUES (%s, %s)",
        (hid, "Existing member"),
    ).lastrowid
    db.execute(
        "INSERT INTO MEAL (household_id, created_by_member_id, eaten_at, note) "
        "VALUES (%s, %s, '2026-12-01 12:00:00', %s)",
        (hid, mid, "Keep diary data"),
    )
    before = {
        name: db.execute(f"SELECT * FROM {name}").fetchall() for name, _ in legacy
    }
    plan = pending_operations(db)
    expected = {"CREATE TABLE ACCOUNT", "ALTER TABLE SESSION ADD COLUMN expires_at"}
    if set(plan) != expected:
        raise RuntimeError(f"Unexpected Account upgrade plan: {plan}")
    print("Legacy upgrade plan:", plan, flush=True)
    apply_schema(db)
    apply_schema(db)
    if pending_operations(db):
        raise RuntimeError("Account upgrade is not idempotent")
    for name, rows in before.items():
        after = db.execute(f"SELECT * FROM {name}").fetchall()
        if name == "SESSION":
            if any(row.pop("expires_at") is not None for row in after):
                raise RuntimeError("Existing sessions must retain NULL expiry")
        if rows != after:
            raise RuntimeError(f"Upgrade changed existing rows in {name}")
    if db.execute("SELECT * FROM ACCOUNT").fetchall():
        raise RuntimeError("Migration must not invent accounts for existing families")
    verify_account_constraints(db)
    print(
        "Account upgrade: all legacy rows preserved; apply twice/check passed",
        flush=True,
    )


def main():
    require_disposable_database()
    from app.db.database import get_connection

    with get_connection() as db:
        rehearse_upgrade(db)


if __name__ == "__main__":
    main()

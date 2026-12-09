"""Explicit additive schema administration; never seed, reset, or drop user data."""

import argparse
import re
from pathlib import Path

from app.db.database import get_connection
from app.db.migrate_e2e import migrate


def schema_statements():
    result = []
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    for statement in schema.split(";"):
        if not statement.strip():
            continue
        match = re.match(
            r"CREATE TABLE IF NOT EXISTS ([A-Z_]+)\s*\(", statement.strip()
        )
        if not match:
            raise ValueError("Only additive CREATE TABLE statements are allowed")
        result.append((match[1], statement.strip()))
    return result


def pending_operations(db):
    existing = {
        row["name"]
        for row in db.execute(
            "SELECT IF(@@lower_case_table_names = 0, TABLE_NAME, "
            "UPPER(TABLE_NAME)) AS name "
            "FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = DATABASE()"
        ).fetchall()
    }
    missing = {table for table, _ in schema_statements()} - existing
    operations = [
        f"CREATE TABLE {table}" for table, _ in schema_statements() if table in missing
    ]
    for operation in migrate(db, dry_run=True):
        match = re.match(
            r"(?:ALTER TABLE|CREATE TABLE|CREATE INDEX \w+ ON) (\w+)", operation
        )
        if match and match[1] not in missing:
            operations.append(operation)
    return operations


def apply_schema(db):
    lock = db.execute(
        "SELECT GET_LOCK('nutriplan_schema_admin', 10) AS acquired"
    ).fetchone()
    if lock["acquired"] != 1:
        raise RuntimeError("Another schema administrator is running")
    try:
        for table, statement in schema_statements():
            exists = db.execute(
                "SELECT 1 FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s",
                (table,),
            ).fetchone()
            if not exists:
                db.execute(statement)
        migrate(db)
        if pending_operations(db):
            raise RuntimeError("Schema still has pending operations")
    finally:
        db.execute("SELECT RELEASE_LOCK('nutriplan_schema_admin')").fetchone()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--check", action="store_true", help="Read-only plan; exits 1 if pending"
    )
    group.add_argument(
        "--apply", action="store_true", help="Apply additive DDL after external backup"
    )
    args = parser.parse_args()
    with get_connection() as db:
        operations = pending_operations(db)
        for operation in operations:
            print(operation)
        if not args.apply:
            return 1 if operations else 0
        apply_schema(db)
    print("Schema ready. No seeds, deletes, or resets were performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

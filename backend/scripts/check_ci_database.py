"""Read-only checks for the disposable MySQL service in GitHub Actions."""

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def verify_database(db, expected_version, require_case_sensitive=True):
    from app.db.schema_admin import schema_statements

    server = db.execute(
        "SELECT VERSION() AS version, @@lower_case_table_names AS table_case"
    ).fetchone()
    if not server["version"].startswith(expected_version + "."):
        raise RuntimeError(
            f"Expected MySQL {expected_version}, got {server['version']}"
        )
    if require_case_sensitive and server["table_case"] != 0:
        raise RuntimeError("Expected lower_case_table_names=0 for the Linux CI gate")
    expected = {table for table, _ in schema_statements()}
    actual = {
        row["table_name"]
        for row in db.execute(
            "SELECT TABLE_NAME AS table_name FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = DATABASE()"
        ).fetchall()
    }
    missing = expected - actual
    if missing:
        raise RuntimeError(f"Missing exact uppercase table names: {sorted(missing)}")
    return {"server": server, "tables": sorted(expected)}


def require_disposable_database():
    """Fail before connecting; shared by the read-only gate and upgrade rehearsal."""
    url = urlsplit(os.environ.get("DATABASE_URL", ""))
    if (
        os.environ.get("NUTRIPLAN_CI_DATABASE") != "1"
        or url.hostname not in {"127.0.0.1", "mysql"}
        or url.path != "/nutriplan"
    ):
        raise SystemExit("Only an explicitly configured disposable CI MySQL is allowed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-version", default="8.4")
    args = parser.parse_args()
    # Never fall back to a developer's .env or an existing database.
    require_disposable_database()
    from app.db.database import get_connection

    with get_connection() as db:
        print(json.dumps(verify_database(db, args.expected_version), indent=2))


if __name__ == "__main__":
    main()

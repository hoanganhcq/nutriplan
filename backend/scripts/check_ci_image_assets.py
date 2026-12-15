"""Read-only image checks with named failures, independent of schema table count."""

import json
from importlib.metadata import distribution
from pathlib import Path

from app.db.schema_admin import schema_statements
from app.services.vietfood import _catalog


def verify_package_data(locate_file):
    """Check installed wheel data, not just the source copied into the image."""
    import app.db

    source = Path(app.db.__file__).parent
    for name in ("schema.sql", "rules.seed.json"):
        installed = Path(locate_file(f"app/db/{name}"))
        if not installed.is_file():
            raise RuntimeError(f"Package data missing: app/db/{name}")
        if installed.read_bytes() != (source / name).read_bytes():
            raise RuntimeError(f"Installed package data differs from runtime: {name}")
    rules = json.loads((source / "rules.seed.json").read_text(encoding="utf-8"))
    if not isinstance(rules, list) or not rules:
        raise RuntimeError("Package rules.seed.json must contain a non-empty rule list")
    return ["schema.sql", "rules.seed.json"]


def verify_schema_assets():
    tables = [table for table, _ in schema_statements()]
    if not tables or len(tables) != len(set(tables)):
        raise RuntimeError("Schema must contain distinct CREATE TABLE statements")
    if "ACCOUNT" not in tables:
        raise RuntimeError("Schema package is missing the Account table")
    return tables


def verify_catalog():
    # _catalog validates JSON schemas, IDs, mappings and source references.
    _, kb, foods, _ = _catalog()
    dishes = sum(
        kb["attributes"].get(food_id, {}).get("entity_type") == "DISH"
        for food_id in foods
    )
    if dishes < 300:
        raise RuntimeError(
            f"Repository-relative KB: expected at least 300 dishes, got {dishes}"
        )
    return len(foods)


def main():
    print("Schema assets:", json.dumps(verify_schema_assets()), flush=True)
    installed = distribution("meal-analysis-backend")
    print(
        "Installed package data:",
        verify_package_data(installed.locate_file),
        flush=True,
    )
    print("Validated repository-relative KB foods:", verify_catalog(), flush=True)


if __name__ == "__main__":
    main()

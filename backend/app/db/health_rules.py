"""Idempotent loader for verified adult health rules in RULE_SOURCE and HEALTH_RULE."""

import json
from pathlib import Path

from app.db.database import get_connection

RULE_SEED_FILE = Path(__file__).with_name("rules.seed.json")
REQUIRED_ENABLED_SOURCE_KEYS = (
    "org",
    "title",
    "year",
    "applicability",
    "url",
    "updatedAt",
)


def load_seed_rules() -> list[dict]:
    rule_seed = json.loads(RULE_SEED_FILE.read_text(encoding="utf-8"))
    if not isinstance(rule_seed, list):
        raise ValueError("rules.seed.json must contain a list")
    return rule_seed


def import_health_rules(db) -> int:
    """Upsert verified RULE_SOURCE and HEALTH_RULE rows idempotently."""
    rule_seed = load_seed_rules()
    for rule in rule_seed:
        source = rule.get("source")
        if source and not all(source.get(key) for key in ("org", "title")):
            raise ValueError(
                f"Rule source for {rule.get('ruleId')} needs org and title"
            )
        if rule.get("enabled") and (
            not source
            or not all(source.get(key) for key in REQUIRED_ENABLED_SOURCE_KEYS)
        ):
            raise ValueError(
                f"Enabled rule {rule.get('ruleId')} must have a complete source"
            )
        source_id = None
        if source:
            source_params = (
                source["org"],
                source["title"],
                source.get("year"),
                source.get("applicability"),
                source.get("url"),
                source.get("updatedAt"),
            )
            stored_source = db.execute(
                """SELECT source_id FROM RULE_SOURCE
                   WHERE organization = %s AND title = %s
                     AND published_year <=> %s AND applicability <=> %s
                     AND source_url <=> %s AND updated_at <=> %s
                   LIMIT 1""",
                source_params,
            ).fetchone()
            if stored_source:
                source_id = stored_source["source_id"]
            else:
                source_id = db.execute(
                    """INSERT INTO RULE_SOURCE
                       (organization, title, published_year, applicability,
                        source_url, updated_at)
                       VALUES (%s, %s, %s, %s, %s, %s)""",
                    source_params,
                ).lastrowid
        db.execute(
            """INSERT INTO HEALTH_RULE
               (rule_code, condition_code, nutrient, scope, operator,
                threshold, unit, severity, source_id, version, enabled,
                rationale, change_log)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE
                condition_code = VALUES(condition_code),
                nutrient = VALUES(nutrient),
                scope = VALUES(scope),
                operator = VALUES(operator),
                threshold = VALUES(threshold),
                unit = VALUES(unit),
                severity = VALUES(severity),
                source_id = VALUES(source_id),
                enabled = VALUES(enabled),
                version = VALUES(version),
                rationale = VALUES(rationale),
                change_log = VALUES(change_log)""",
            (
                rule["ruleId"],
                rule["condition"],
                rule["nutrient"],
                rule["scope"],
                rule["operator"],
                rule["threshold"],
                rule["unit"],
                rule["severityWhenViolated"],
                source_id,
                rule["version"],
                bool(rule.get("enabled", False)),
                rule.get("rationale"),
                json.dumps(rule.get("changeLog") or [], ensure_ascii=False),
            ),
        )
    return len(rule_seed)


if __name__ == "__main__":
    with get_connection() as db:
        count = import_health_rules(db)
    print(f"Health rules ready: {count} rules")


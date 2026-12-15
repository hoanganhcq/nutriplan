import time
from threading import Lock
from urllib.error import URLError
from urllib.request import Request

from mysql.connector import Error as MySQLError

from app.core.config import settings
from app.core.vision_http import urlopen
from app.db.database import get_connection
from app.repositories import health_repository
from app.schemas.health import HealthResponse, ServiceHealth
from app.services import (
    local_explanation,
    medical_llm,
    vietfood,
    vision_service,
)

# On-demand, process-wide coalescing: at most one tunnel probe per five minutes
# for a fixed provider configuration, regardless of tabs or /health callers.
VISION_READINESS_TTL_SECONDS = 300
_vision_readiness_lock = Lock()
_vision_readiness_cache = None


def cached_vision_status():
    global _vision_readiness_cache
    if vision_service.mode() != "http":
        return vision_status()
    fingerprint = (
        settings.vision_url,
        settings.vision_health_url,
        settings.vision_api_key,
        settings.vision_health_timeout_seconds,
        vision_service.local_fallback_ready(),
    )
    with _vision_readiness_lock:
        if _vision_readiness_cache is not None:
            key, expires, result = _vision_readiness_cache
            if key == fingerprint and time.monotonic() < expires:
                return result
        result = vision_status()
        _vision_readiness_cache = (
            fingerprint,
            time.monotonic() + VISION_READINESS_TTL_SECONDS,
            result,
        )
        return result


def database_ready():
    try:
        from app.db.schema_admin import schema_statements

        with get_connection() as db:
            db.execute("SELECT 1").fetchone()
            import re

            expected = {
                (table, column)
                for table, sql in schema_statements()
                for column in re.findall(r"^    ([a-z][a-z_0-9]*)\s", sql, re.MULTILINE)
            }
            present = {
                (row["table_name"], row["column_name"])
                for row in db.execute(
                    "SELECT IF(@@lower_case_table_names = 0, TABLE_NAME, "
                    "UPPER(TABLE_NAME)) "
                    "AS table_name, COLUMN_NAME AS column_name "
                    "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE()"
                ).fetchall()
            }
            return expected <= present
    except (MySQLError, ValueError, OSError):
        return False


def vision_status():
    if vision_service.mode() == "vietfood":
        return "ok" if vietfood.available() else "degraded"
    # An inference URL alone does not establish that a provider is reachable.
    if (
        vision_service.mode() != "http"
        or not settings.vision_url
        or not settings.vision_health_url
    ):
        return "degraded"
    try:
        request = Request(
            settings.vision_health_url,
            headers=(
                {"Authorization": f"Bearer {settings.vision_api_key}"}
                if settings.vision_api_key
                else {}
            ),
        )
        with urlopen(
            request, timeout=settings.vision_health_timeout_seconds
        ) as response:
            if 200 <= response.status < 300:
                return "ok"
    except (URLError, OSError, ValueError):
        pass
    return "ok" if vision_service.local_fallback_ready() else "down"


def health_check() -> HealthResponse:
    db_status = "ok"
    versions = []
    try:
        with get_connection() as db:
            versions = health_repository.probe(db)
    except (MySQLError, ValueError, OSError):
        db_status = "down"
    vision = cached_vision_status()
    return HealthResponse(
        status=(
            "ok"
            if db_status == "ok" and vision == "ok" and len(versions) <= 1
            else "degraded"
        ),
        version=settings.app_version,
        ruleset_version=versions[0] if len(versions) == 1 else None,
        services=ServiceHealth(
            db=db_status,
            vision=vision,
            llm=(
                local_explanation.status()
                if settings.llm_provider in {None, "local_llama"}
                else "configured"
                if medical_llm.configured()
                else "disabled"
            ),
        ),
    )

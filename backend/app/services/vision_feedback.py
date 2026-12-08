"""Review supervised VietFood labels and rank the known dish variants."""

import asyncio
import json
import logging
from functools import lru_cache
from hashlib import sha256
from http.client import HTTPException

from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.exceptions import AppException
from app.db.database import get_connection
from app.repositories import vision_feedback_repository as repository
from app.services import local_explanation

logger = logging.getLogger(__name__)


def enabled():
    return settings.vision_feedback_enabled and settings.environment in (
        "development", "dev", "test"
    )


@lru_cache(maxsize=1)
def model_version():
    from app.services.vietfood import KB_DIR, MODEL_DIR

    checksum = sha256((MODEL_DIR / "manifest.json").read_bytes())
    checksum.update((KB_DIR / "data/model_mapping.json").read_bytes())
    return checksum.hexdigest()


def record_suggestions(db, session_id, meal_id, recognition):
    version = model_version()
    votes = {
        (row["class_id"], row["food_id"]): row["votes"]
        for row in repository.rankings(db, version)
    }
    for suggestion in recognition:
        class_id = suggestion["class_id"]
        suggestion["dishes"].sort(
            key=lambda dish: -votes.get((class_id, dish["dishId"]), 0)
        )
        suggestion["recognitionId"] = repository.record(
            db, meal_id, session_id, version, class_id
        )


def attach(db, session_id, meal_id, recognition_id, item_id):
    if recognition_id and enabled() and not repository.attach(
        db, meal_id, session_id, recognition_id, item_id
    ):
        raise AppException("CONFLICT", "Recognition is unavailable for this meal", 409)


def _moderate(model_class, food_name, candidates):
    payload = {
        "model": local_explanation.MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Check a human food label against a visual model class and its "
                    "catalog variants. Accept only a plausible match. If ambiguous "
                    "or inconsistent, choose needs_review. Check label consistency "
                    "using the supplied names. Return only the JSON decision."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "class": model_class,
                        "humanLabel": food_name,
                        "variants": candidates,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        "response_format": {
            "type": "json_schema",
            "schema": {
                "type": "object",
                "properties": {
                    "decision": {"type": "string", "enum": ["accepted", "needs_review"]}
                },
                "required": ["decision"],
                "additionalProperties": False,
            },
        },
        "max_tokens": 24,
        "temperature": 0,
        "cache_prompt": False,
    }
    try:
        result = local_explanation.request(
            "/v1/chat/completions", payload=payload, timeout=10
        )
        decision = json.loads(result["choices"][0]["message"]["content"])["decision"]
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
        return None
    return decision if decision in ("accepted", "needs_review") else None


def review_label(row):
    from app.services.vietfood import _catalog

    if row["model_version"] != model_version():
        return "needs_review"
    _, kb, foods, _ = _catalog()
    entry = next(
        (
            item for item in kb["mapping"]["entries"]
            if item["dataset_class_id"] == row["class_id"]
        ),
        None,
    )
    selected = row["vietfood_food_id"]
    if not entry or selected not in entry["candidate_food_ids"]:
        return "needs_review"
    candidates = [foods[food_id]["name_vi"] for food_id in entry["candidate_food_ids"]]
    return _moderate(entry["name_vi"], foods[selected]["name_vi"], candidates)


def review_one():
    # Serialize reviewers while allowing meal edits during inference.
    with get_connection() as lock:
        acquired = lock.execute(
            "SELECT GET_LOCK('nutriplan_vision_review', 0) AS acquired"
        ).fetchone()
        if acquired["acquired"] != 1:
            return False
        try:
            with get_connection() as db:
                row = repository.next_closed_label(db)
            if not row:
                return False
            decision = review_label(row)
            with get_connection() as db:
                repository.finish(db, row, decision)
            return True
        finally:
            lock.execute("SELECT RELEASE_LOCK('nutriplan_vision_review')").fetchone()


async def run_worker(stop):
    while not stop.is_set():
        try:
            if await run_in_threadpool(review_one):
                continue
        except Exception as exc:
            logger.warning("Vision label review deferred: %s", type(exc).__name__)
        try:
            await asyncio.wait_for(stop.wait(), timeout=5)
        except TimeoutError:
            pass

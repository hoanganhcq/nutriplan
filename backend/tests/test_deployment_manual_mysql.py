"""Real MySQL, real catalog; all test writes roll back via integration fixture."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.schema_admin import apply_schema, pending_operations
from app.dependencies import get_db
from app.main import app
from app.services.vietfood import import_catalog

pytestmark = pytest.mark.integration


def test_manual_entry_persists_with_ai_disabled_and_is_private(monkeypatch):
    monkeypatch.setattr(settings, "vision_provider", "unavailable")
    db = next(app.dependency_overrides[get_db]())
    assert not pending_operations(db)
    with TestClient(app) as health_client:
        assert health_client.get("/health/ready").status_code == 200
    import_catalog(db)
    with TestClient(app) as client:
        assert client.post("/meals", json={}).status_code == 401
        token = client.post("/sessions").json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        hid = client.post(
            "/households", headers=headers, json={"name": "Deployment test only"}
        ).json()["household_id"]
        consent = client.put(
            "/consents",
            headers=headers,
            json={
                "householdId": hid,
                "policyVersion": "0.1",
                "consents": {"store_health_profile": True},
            },
        )
        assert consent.status_code == 200
        dish = client.get("/dishes?limit=1", headers=headers).json()["data"][0]
        created = client.post(
            "/meals",
            headers=headers,
            json={
                "householdId": hid,
                "items": [{"dishId": dish["dishId"], "grams": 100}],
            },
        )
        assert created.status_code == 201, created.text
        meal_id = created.json()["data"]["mealId"]
        saved = client.get(f"/meals/{meal_id}", headers=headers).json()["data"]
        assert saved["items"][0]["dishId"] == dish["dishId"]
        assert saved["items"][0]["grams"] == 100
        assert saved["status"] == "draft"
        assert (
            db.execute(
                "SELECT image_count FROM MEAL WHERE meal_id = %s", (meal_id,)
            ).fetchone()["image_count"]
            == 0
        )
        other = client.post("/sessions").json()["token"]
        assert (
            client.get(
                f"/meals/{meal_id}", headers={"Authorization": f"Bearer {other}"}
            ).status_code
            == 404
        )
        # Applying an already-current schema must preserve session and meal data.
        apply_schema(db)
        assert client.get(f"/meals/{meal_id}", headers=headers).status_code == 200
        assert db.execute(
            "SELECT meal_id FROM MEAL WHERE meal_id = %s", (meal_id,)
        ).fetchone()

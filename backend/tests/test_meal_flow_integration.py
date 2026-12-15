"""Exercise the browser's meal flow against MySQL with rollback per test."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.exceptions import AppException
from app.dependencies import get_db
from app.main import app

pytestmark = pytest.mark.integration


def test_upload_review_explain_and_record_without_nutrition_rules(monkeypatch):
    monkeypatch.setattr(settings, "vision_mock_detections", "[]")

    def unavailable(*args):
        raise AppException("LLM_UNAVAILABLE", "Test outage", 503)

    monkeypatch.setattr("app.services.local_explanation.select", unavailable)
    # The integration fixture supplies one transaction for all API calls.
    db = next(app.dependency_overrides[get_db]())
    dish_id = db.execute(
        """INSERT INTO FOOD_ITEM
           (name, category, kcal_per_100g, protein_per_100g,
            carb_per_100g, fat_per_100g, source_name, source_url)
           VALUES (%s, 'dish', 100, 4, 20, 1, 'Test source', 'https://example.test')""",
        ("PR meal flow test dish",),
    ).lastrowid

    with TestClient(app) as client:
        session = client.post("/sessions")
        assert session.status_code == 201
        headers = {"Authorization": f"Bearer {session.json()['token']}"}
        household = client.post(
            "/households", headers=headers, json={"name": "PR test household"}
        )
        assert household.status_code == 201
        household_id = household.json()["household_id"]
        consent = client.put(
            "/consents",
            headers=headers,
            json={
                "householdId": household_id,
                "policyVersion": "0.1",
                "consents": {"store_health_profile": True},
            },
        )
        assert consent.status_code == 200
        member = client.post(
            "/members",
            headers=headers,
            json={"householdId": household_id, "name": "PR test member", "age": 30},
        )
        assert member.status_code == 201
        member_id = member.json()["data"]["memberId"]

        uploaded = client.post(
            "/meals/analyze",
            headers=headers,
            data={"householdId": str(household_id), "memberIds": f"[{member_id}]"},
            files={"images": ("meal.png", b"\x89PNG\r\n\x1a\nmock", "image/png")},
        )
        assert uploaded.status_code == 201, uploaded.text
        meal_id = uploaded.json()["data"]["mealId"]
        assert uploaded.json()["data"]["status"] == "draft"
        empty = client.post(
            f"/meals/{meal_id}/explain",
            headers=headers,
            json={"memberId": member_id, "mealRevision": 1},
        )
        assert empty.status_code == 422
        assert empty.json()["error"]["code"] == "MEAL_NOT_READY"

        added = client.post(
            f"/meals/{meal_id}/items",
            headers=headers,
            json={"dishId": dish_id, "grams": 125, "confirmWeight": True},
        )
        assert added.status_code == 201, added.text
        assert added.json()["data"]["items"][0]["isEstimate"] is False
        stale = client.post(
            f"/meals/{meal_id}/explain",
            headers=headers,
            json={"memberId": member_id, "mealRevision": 1},
        )
        assert stale.status_code == 409
        assert stale.json()["error"]["code"] == "MEAL_CHANGED"
        assessed = client.post(
            f"/meals/{meal_id}/assessments",
            headers=headers,
            json={"memberIds": [member_id]},
        )
        assert assessed.status_code == 200, assessed.text
        assessment = assessed.json()["data"]["assessments"][0]
        assert assessment["level"] == "NUTRITION_SUMMARY"
        assert assessment["reasons"] == []
        assert not assessment["hardConstraintsPassed"]
        assert assessment["keyMetrics"]["kcal"] == 125
        explanation = client.post(
            f"/meals/{meal_id}/explain",
            headers=headers,
            json={
                "memberId": member_id,
                "mealRevision": added.json()["data"]["revision"],
            },
        )
        assert explanation.status_code == 503, explanation.text
        assert explanation.json()["error"]["code"] == "LLM_UNAVAILABLE"

        monkeypatch.setattr(
            "app.services.local_explanation.select",
            lambda context, options: options[0],
        )
        explained_llm = client.post(
            f"/meals/{meal_id}/explain",
            headers=headers,
            json={
                "memberId": member_id,
                "mealRevision": added.json()["data"]["revision"],
            },
        )
        assert explained_llm.status_code == 200, explained_llm.text
        assert explained_llm.json()["data"]["generatedBy"] == "llm"
        advice = explained_llm.json()["data"]["advice"][0]
        assert advice["adviceId"] == "GENERAL_BALANCE"
        assert advice["source"]["url"].startswith("https://professional.heart.org/")
        confirmed = client.post(
            f"/meals/{meal_id}/confirm",
            headers=headers,
            json={"eatenBy": [member_id]},
        )
        assert confirmed.status_code == 200, confirmed.text
        journal = client.get("/meals", headers=headers)
        assert journal.status_code == 200
        recorded = next(
            row for row in journal.json()["data"] if row["mealId"] == meal_id
        )
        assert recorded["status"] == "confirmed"
        assert recorded["levels"] == [
            {"memberId": member_id, "level": "NUTRITION_SUMMARY"}
        ]

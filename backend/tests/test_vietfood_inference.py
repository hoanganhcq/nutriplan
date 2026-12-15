"""Opt-in inference through meal APIs; all test database changes are rolled back."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services import vietfood

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_VIETFOOD_TESTS") != "1", reason="Local model opt-in"
    ),
]


def test_real_local_model_to_meal_and_nutrition(monkeypatch):
    image = Path(os.environ["VIETFOOD_TEST_IMAGE"])
    assert image.is_file()
    monkeypatch.setattr(settings, "vision_provider", "vietfood")
    assert vietfood.initialize()
    client = TestClient(app)
    assert client.get("/health").json()["services"]["vision"] == "ok"
    token = client.post("/sessions").json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    household = client.post(
        "/households", headers=headers, json={"name": "VietFood rollback test"}
    ).json()["household_id"]
    consent = client.put(
        "/consents",
        headers=headers,
        json={
            "householdId": household,
            "policyVersion": "0.1",
            "consents": {"store_health_profile": True},
        },
    )
    assert consent.status_code == 200, consent.text
    member = client.post(
        "/members",
        headers=headers,
        json={
            "householdId": household,
            "name": "Simulated inference test",
            "age": 30,
            "isSimulated": True,
        },
    ).json()["data"]["memberId"]
    response = client.post(
        "/meals/analyze",
        headers=headers,
        data={
            "householdId": str(household),
            "mealType": "lunch",
            "memberIds": f"[{member}]",
        },
        files={"images": ("food.jpg", image.read_bytes(), "image/jpeg")},
    )
    assert response.status_code == 201, response.text
    meal = response.json()["data"]
    assert meal["status"] == "draft"
    assert meal["items"] == []
    assert "PORTION_UNVALIDATED" in meal["warnings"]
    suggestions = [row for row in meal["recognition"] if row["dishes"]]
    assert suggestions, "Use a food image detected and mapped by this model"
    suggestion = suggestions[0]
    dish = suggestion["dishes"][0]
    print(
        f"Actual inference: {suggestion['name']}; "
        f"score={suggestion['confidence']:.4f}; "
        f"estimated grams={suggestion['grams']}"
    )
    added = client.post(
        f"/meals/{meal['mealId']}/items",
        headers=headers,
        json={
            "dishId": dish["dishId"],
            "grams": 100,
            "confirmWeight": True,
            "suggestionId": suggestion["suggestionId"],
        },
    )
    assert added.status_code == 201, added.text
    saved = client.get(f"/meals/{meal['mealId']}", headers=headers).json()["data"]
    assert saved["items"][0]["grams"] == 100
    assert saved["items"][0]["isEstimate"] is False
    assert saved["totals"]["kcal"] > 0
    assessed = client.post(
        f"/meals/{meal['mealId']}/assessments",
        headers=headers,
        json={"memberIds": [member]},
    )
    assert assessed.status_code == 200, assessed.text
    assessment = assessed.json()["data"]["assessments"][0]
    assert assessment["keyMetrics"]["kcal"] == saved["totals"]["kcal"]
    monkeypatch.setattr(
        "app.services.local_explanation.select",
        lambda context, options: options[0],
    )
    explained = client.post(
        f"/meals/{meal['mealId']}/explain",
        headers=headers,
        json={"memberId": member, "mealRevision": saved["revision"], "maxWords": 120},
    )
    assert explained.status_code == 200, explained.text
    explanation = explained.json()["data"]
    assert explanation["generatedBy"] == "llm"
    assert explanation["explanation"]
    assert all(
        advice["adviceId"] and advice["source"]["url"]
        for advice in explanation["advice"]
    )
    print(f"Assessment {assessment['level']}; explanation {explanation['generatedBy']}")
    recorded = client.post(
        f"/meals/{meal['mealId']}/confirm", headers=headers, json={"eatenBy": [member]}
    )
    assert recorded.status_code == 200, recorded.text
    assert recorded.json()["data"]["journalEntries"] == [
        {"memberId": member, "level": assessment["level"]}
    ]
    diary = client.get("/meals", headers=headers).json()["data"]
    assert len(diary) == 1 and diary[0]["status"] == "confirmed"
    assert diary[0]["mealId"] == meal["mealId"]
    invalid = client.post(
        "/meals/analyze",
        headers=headers,
        data={"householdId": str(household)},
        files={"images": ("bad.jpg", b"\xff\xd8\xffbroken", "image/jpeg")},
    )
    assert invalid.status_code == 422, invalid.text

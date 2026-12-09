"""Exercise the browser's meal flow against MySQL with rollback per test."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.dependencies import get_db
from app.main import app
from app.services import vietfood

pytestmark = pytest.mark.integration


def test_upload_review_assess_and_keep_unverified_meal_as_draft(monkeypatch):
    monkeypatch.setattr(settings, "vision_mock_detections", "[]")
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
        portion_path = f"/meals/{meal_id}/portion-estimate"
        image_bytes = b"\x89PNG\r\n\x1a\nmock"
        files = {"image": ("meal.png", image_bytes, "image/png")}
        invalid = client.post(
            portion_path,
            headers=headers,
            files=files,
            data={"bbox": "[0.5, 0.1, 0.2, 0.8]"},
        )
        assert invalid.status_code == 422

        def estimate(content, bbox):
            assert content == image_bytes
            assert bbox == [0.1, 0.2, 0.5, 0.8]
            return 125

        monkeypatch.setattr(vietfood, "estimate_region", estimate)
        region = {"bbox": "[0.1, 0.2, 0.5, 0.8]"}
        suggested = client.post(portion_path, headers=headers, files=files, data=region)
        assert suggested.status_code == 200, suggested.text
        assert suggested.json()["data"]["grams"] == 125
        monkeypatch.setattr(vietfood, "estimate_region", lambda *_: None)
        unavailable = client.post(portion_path, headers=headers, files=files, data=region)
        assert unavailable.json()["data"]["grams"] is None
        unchanged = client.get(f"/meals/{meal_id}", headers=headers).json()["data"]
        assert unchanged["items"] == []
        assert unchanged["revision"] == uploaded.json()["data"]["revision"]

        nutrition_path = f"/meals/{meal_id}/nutrition"
        assert client.get(nutrition_path, headers=headers).status_code == 422

        added = client.post(
            f"/meals/{meal_id}/items",
            headers=headers,
            json={"dishId": dish_id, "grams": 125, "confirmWeight": True},
        )
        assert added.status_code == 201, added.text
        draft = added.json()["data"]
        assert draft["items"][0]["isEstimate"] is False
        nutrition = client.get(
            nutrition_path, headers=headers, params={"revision": draft["revision"]}
        )
        assert nutrition.status_code == 200
        metrics = {
            metric["key"]: metric for metric in nutrition.json()["data"]["metrics"]
        }
        assert len(metrics) == 11
        assert metrics["kcal"]["value"] == 125
        assert metrics["sodiumMg"]["value"] is None
        assert metrics["sodiumMg"]["knownItems"] == 0
        assert (
            client.get(
                nutrition_path,
                headers=headers,
                params={"revision": draft["revision"] - 1},
            ).status_code
            == 409
        )
        assert (
            client.post(
                f"/meals/{meal_id}/medical-advice",
                headers=headers,
                json={"memberId": member_id, "revision": draft["revision"] - 1},
            ).status_code
            == 409
        )
        assessed = client.post(
            f"/meals/{meal_id}/assessments",
            headers=headers,
            json={"memberIds": [member_id]},
        )
        assert assessed.status_code == 200, assessed.text
        assert assessed.json()["data"]["assessments"][0]["level"] == "INSUFFICIENT_DATA"
        confirmed = client.post(
            f"/meals/{meal_id}/confirm",
            headers=headers,
            json={"eatenBy": [member_id]},
        )
        assert confirmed.status_code == 409
        journal = client.get("/meals?status=all", headers=headers)
        assert journal.status_code == 200
        assert any(
            row["mealId"] == meal_id and row["status"] == "draft"
            for row in journal.json()["data"]
        )

        class SoupDetector:
            def predict(self, _image):
                return {
                    "schema_version": "1.0.0",
                    "image": {"width": 100, "height": 100, "sha256_rgb": "synthetic"},
                    "warnings": [],
                    "detections": [{
                        "dataset_class_id": 21, "detection_id": 1, "label": "Canh",
                        "bbox_xyxy": [10, 10, 80, 80], "confidence": 0.9,
                        "portion": {"estimated_mass_g": 180},
                    }],
                }

        monkeypatch.setattr(settings, "vision_provider", "vietfood")
        monkeypatch.setattr(vietfood, "available", lambda: True)
        monkeypatch.setattr(vietfood, "_model", SoupDetector)
        uploaded = client.post(
            "/meals/analyze", headers=headers,
            data={"householdId": str(household_id), "memberIds": f"[{member_id}]"},
            files={"images": ("meal.png", image_bytes, "image/png")},
        )
        assert uploaded.status_code == 201, uploaded.text
        soup_draft = uploaded.json()["data"]
        suggestion = soup_draft["recognition"][0]
        assert suggestion["name"] == "Canh"
        recipe = suggestion["dishes"][0]
        assert recipe["name"] == "Canh khổ qua nhồi thịt" and recipe["referencePortion"]

        item_path = f"/meals/{soup_draft['mealId']}/items"
        assert client.post(
            item_path, headers=headers,
            json={"dishId": recipe["dishId"], "grams": 180, "confirmWeight": True},
        ).status_code == 422
        soup = client.post(
            item_path, headers=headers,
            json={"dishId": recipe["dishId"], "referenceServings": 0.5},
        ).json()["data"]["items"][0]
        assert soup["referenceServings"] == 0.5 and soup["grams"] is None
        assert soup["nutrition"]["kcal"] == 63.5
        nutrition = client.get(f"/meals/{soup_draft['mealId']}/nutrition", headers=headers)
        metrics = {metric["key"]: metric for metric in nutrition.json()["data"]["metrics"]}
        assert metrics["sodiumMg"]["value"] == 209.8
        assert metrics["sodiumMg"]["estimates"][0]["method"] == "reference_recipe"
        assert metrics["potassiumMg"]["value"] is None
        assert metrics["potassiumMg"]["missingDishNames"] == [soup["name"]]
        updated = client.patch(
            f"{item_path}/{soup['itemId']}", headers=headers, json={"dishId": dish_id, "grams": 125}
        )
        assert updated.json()["data"]["items"][0]["grams"] == 125
        undone = client.post(
            f"/meals/{soup_draft['mealId']}/undo", headers=headers, json={"steps": 1}
        )
        assert undone.json()["data"]["meal"]["items"][0]["referenceServings"] == 0.5

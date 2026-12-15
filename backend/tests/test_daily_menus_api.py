"""UC2 workflow with synthetic food data inside a rolled-back transaction."""

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_db
from app.main import app

pytestmark = pytest.mark.integration


@pytest.fixture
def daily_menu_client(monkeypatch):
    monkeypatch.setattr(
        "app.services.menu_plan_service.rule_repository.enabled_rules", lambda _db: []
    )
    with TestClient(app) as client:
        token = client.post("/sessions").json()["token"]
        client.headers["Authorization"] = f"Bearer {token}"
        household = client.post("/households", json={"name": "UC2 test household"})
        assert household.status_code == 201, household.text
        household_id = household.json()["household_id"]
        _consent(client, household_id)
        response = client.post(
            f"/households/{household_id}/members",
            json={
                "name": "Synthetic adult",
                "age": 40,
                "conditions": ["diabetes", "kidney_disease", "cardiovascular_disease"],
            },
        )
        assert response.status_code == 201, response.text
        member_id = response.json()["member_id"]
        db = next(app.dependency_overrides[get_db]())
        dish_ids = []
        for index in range(6):
            dish_ids.append(
                db.execute(
                    """INSERT INTO FOOD_ITEM
                   (name, category, entity_type, source_name, source_url,
                    kcal_per_100g, protein_per_100g, carb_per_100g, fat_per_100g,
                    default_portion_g, allergen_codes, allergen_verified)
                   VALUES (%s, 'uc2-test-meal', 'DISH', 'SYNTHETIC_TEST_ONLY',
                           'https://example.test/uc2', %s, 10, 20, 5,
                           150, '[]', TRUE)""",
                    (f"UC2 synthetic dish {index}", 200 + index * 10),
                ).lastrowid
            )
        yield client, household_id, member_id, dish_ids


def _consent(client, household_id, enabled=True):
    response = client.put(
        "/consents",
        json={
            "householdId": household_id,
            "policyVersion": "0.1",
            "consents": {"store_health_profile": enabled},
        },
    )
    assert response.status_code == 200, response.text


def _payload(member_id, dish_ids):
    return {
        "memberId": member_id,
        "startDate": "2026-12-06",
        "days": 1,
        "energyGoalKcal": 2100,
        "planningMode": "draft",
        "preferDishIds": dish_ids,
        "seed": 17,
    }


def test_daily_menu_can_be_previewed_then_confirmed_and_saved(daily_menu_client):
    client, _, member_id, dish_ids = daily_menu_client
    draft_response = client.post(
        "/menu-plans/draft", json=_payload(member_id, dish_ids)
    )
    assert draft_response.status_code == 200, draft_response.text
    draft = draft_response.json()["data"]
    assert "planId" not in draft
    assert draft["memberId"] == member_id

    items = [
        {
            "dishId": item["dishId"],
            "grams": item["grams"],
            "mealType": meal["mealType"],
            "dayIndex": 1,
        }
        for meal in draft["days"][0]["meals"]
        for item in meal["items"]
    ]
    draft_payload = {
        "memberId": member_id,
        "startDate": draft["startDate"],
        "energyGoalKcal": draft["energyGoalKcal"],
        "planningMode": "draft",
        "items": items,
    }
    alternatives = client.post(
        "/menu-plans/draft/alternatives",
        json={**draft_payload, "itemId": 1},
    )
    assert alternatives.status_code == 200, alternatives.text
    exported = client.post("/menu-plans/draft/export", json=draft_payload)
    assert exported.status_code == 200, exported.text
    assert exported.content.startswith(b"%PDF-1.4")
    saved_response = client.post(
        "/menu-plans/confirm",
        json=draft_payload,
    )
    assert saved_response.status_code == 201, saved_response.text
    saved = saved_response.json()["data"]
    assert saved["planId"] > 0
    assert saved["days"][0]["dayTotals"] == draft["days"][0]["dayTotals"]


def test_daily_menu_complete_workflow_keeps_grams_energy_and_locked_items(
    daily_menu_client,
):
    client, _, member_id, dish_ids = daily_menu_client
    created = client.post("/menu-plans/generate", json=_payload(member_id, dish_ids))
    assert created.status_code == 201, created.text
    plan = created.json()["data"]
    plan_id = plan["planId"]
    assert plan["energyGoalKcal"] == 2100
    assert len(plan["days"]) == 1
    day = plan["days"][0]
    assert {meal["mealType"] for meal in day["meals"]} == {
        "breakfast",
        "lunch",
        "dinner",
    }
    assert day["dayTotals"]["energyKcal"] == pytest.approx(2100, abs=1)
    meals = {meal["mealType"]: meal for meal in day["meals"]}
    assert 1 <= len(meals["breakfast"]["items"]) <= 2
    assert all(3 <= len(meals[meal]["items"]) <= 5 for meal in ("lunch", "dinner"))
    assert all(
        meals[meal]["totals"]["energyKcal"] > meals["dinner"]["totals"]["energyKcal"]
        for meal in ("breakfast", "lunch")
    )
    assert all(
        len({item["dishId"] for item in meal["items"]}) == len(meal["items"])
        for meal in meals.values()
    )
    assert plan["validation"]["hardConstraintsPassed"] is False
    assert plan["validation"]["assessmentStatus"] == "INSUFFICIENT_DATA"
    assert any(
        issue["type"] == "medical_kb" and "bản nháp" in issue["message"]
        for issue in plan["validation"]["warnings"]
    )
    items = [item for meal in day["meals"] for item in meal["items"]]
    assert all(item["dishId"] in dish_ids and item["grams"] > 0 for item in items)
    assert sum(item["nutrition"]["energyKcal"] for item in items) == pytest.approx(
        day["dayTotals"]["energyKcal"], abs=0.05
    )

    updated = client.put(
        f"/profiles/{plan['memberId']}",
        json={
            "name": "Synthetic adult",
            "age": 40,
            "conditions": ["diabetes", "kidney_disease", "cardiovascular_disease"],
            "energy_target_kcal": 2500,
        },
    )
    assert updated.status_code == 200, updated.text
    assert client.get(f"/menu-plans/{plan_id}").json()["data"]["energyGoalKcal"] == 2100

    locked = items[0]
    response = client.put(
        f"/menu-plans/{plan_id}/items/{locked['itemId']}/lock", json={"locked": True}
    )
    assert response.status_code == 200, response.text
    regenerated = client.post(
        f"/menu-plans/{plan_id}/regenerate", json={"scope": "all_unlocked", "seed": 23}
    )
    assert regenerated.status_code == 200, regenerated.text
    regenerated_plan = regenerated.json()["data"]
    new_items = [
        item for meal in regenerated_plan["days"][0]["meals"] for item in meal["items"]
    ]
    assert next(item for item in new_items if item["itemId"] == locked["itemId"]) == {
        **locked,
        "locked": True,
    }
    assert regenerated_plan["days"][0]["dayTotals"]["energyKcal"] == pytest.approx(
        2100, abs=1
    )
    regenerated_meals = {
        meal["mealType"]: meal for meal in regenerated_plan["days"][0]["meals"]
    }
    assert {meal: len(row["items"]) for meal, row in regenerated_meals.items()} == {
        meal: len(row["items"]) for meal, row in meals.items()
    }
    assert all(
        regenerated_meals[meal]["totals"]["energyKcal"]
        > regenerated_meals["dinner"]["totals"]["energyKcal"]
        for meal in ("breakfast", "lunch")
    )

    current = next(item for item in new_items if not item["locked"])
    alternatives = client.get(
        f"/menu-plans/{plan_id}/items/{current['itemId']}/alternatives"
    )
    assert alternatives.status_code == 200, alternatives.text
    choice = alternatives.json()["data"][0]
    rejected = client.patch(
        f"/menu-plans/{plan_id}/items/{current['itemId']}",
        json={"dishId": choice["dishId"], "grams": 9999},
    )
    assert rejected.status_code == 422, rejected.text
    assert any(
        issue["type"] == "meal_layout"
        for issue in rejected.json()["error"]["details"]["violations"]
    )
    replacement = client.patch(
        f"/menu-plans/{plan_id}/items/{current['itemId']}",
        json={"dishId": choice["dishId"], "grams": choice["grams"]},
    )
    assert replacement.status_code == 200, replacement.text
    undone = client.post(f"/menu-plans/{plan_id}/undo", json={"steps": 1})
    assert undone.status_code == 200, undone.text
    assert undone.json()["data"]["energyGoalKcal"] == 2100
    validation = client.post(f"/menu-plans/{plan_id}/validate")
    assert validation.status_code == 200
    assert validation.json()["data"]["assessmentStatus"] == "INSUFFICIENT_DATA"
    exported = client.get(f"/menu-plans/{plan_id}/export?format=pdf")
    assert exported.status_code == 200, exported.text
    assert exported.content.startswith(b"%PDF")
    assert b"BAN DU THAO" in exported.content
    assert client.get("/menu-plans").json()["data"][0]["days"] == 1

    token = client.post("/sessions").json()["token"]
    assert (
        client.get(
            f"/menu-plans/{plan_id}", headers={"Authorization": f"Bearer {token}"}
        ).status_code
        == 404
    )


def test_energy_preview_does_not_need_profile_or_use_medical_rules(
    daily_menu_client, monkeypatch
):
    client, household_id, _, _ = daily_menu_client
    _consent(client, household_id, enabled=False)

    def unexpected_call(*args):
        pytest.fail("The preview must not load a member or medical rules")

    monkeypatch.setattr("app.services.menu_plan_service.member", unexpected_call)
    monkeypatch.setattr(
        "app.services.menu_plan_service.rule_repository.enabled_rules", unexpected_call
    )
    response = client.post(
        "/menu-plans/preview", json={"startDate": "2026-12-08", "energyGoalKcal": 2100}
    )
    assert response.status_code == 200, response.text
    plan = response.json()["data"]
    assert "planId" not in plan and "memberId" not in plan
    day = plan["days"][0]
    meals = {meal["mealType"]: meal for meal in day["meals"]}
    assert day["dayTotals"]["energyKcal"] == pytest.approx(2100, rel=0.05)
    assert set(meals) == {"breakfast", "lunch", "dinner"}
    assert all(item["grams"] > 0 for meal in meals.values() for item in meal["items"])
    assert client.get("/menu-plans").json()["data"] == []


def test_daily_menu_requires_consent_and_rejects_multiday_requests(daily_menu_client):
    client, household_id, member_id, dish_ids = daily_menu_client
    payload = _payload(member_id, dish_ids)
    _consent(client, household_id, enabled=False)
    assert client.post("/menu-plans/generate", json=payload).status_code == 403
    _consent(client, household_id)
    assert (
        client.post("/menu-plans/generate", json={**payload, "days": 2}).status_code
        == 422
    )
    assert (
        client.post(
            "/menu-plans/generate", json={**payload, "energyGoalKcal": 0}
        ).status_code
        == 422
    )

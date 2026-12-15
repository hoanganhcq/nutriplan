"""Release audit on disposable MySQL ONLY, never Railway or an existing database.

Consent tests assert the required denial and verify no data changes on refusal.
Synthetic rules exercise state transitions, NOT clinical correctness
or real KB readiness.
"""

import hashlib
import os

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_db
from app.main import app
from app.services.vietfood import import_catalog

pytestmark = pytest.mark.integration


@pytest.fixture
def audit_context():
    # Must be enabled only by the disposable-mysqld runner, never regular local tests.
    if (
        os.getenv("NUTRIPLAN_RELEASE_AUDIT") != "disposable-mysql-only"
        and os.getenv("NUTRIPLAN_CI_DATABASE") != "1"
    ):
        pytest.skip("Release audit requires the disposable MySQL runner")
    db = next(app.dependency_overrides[get_db]())
    import_catalog(db)
    with TestClient(app) as client:
        users = []
        for label in ("A", "B"):
            response = client.post("/sessions")
            assert response.status_code == 201
            session = response.json()
            headers = {"Authorization": f"Bearer {session['token']}"}
            hid = client.post(
                "/households", headers=headers, json={"name": f"Audit {label}"}
            ).json()["household_id"]
            assert (
                client.put(
                    "/consents",
                    headers=headers,
                    json={
                        "householdId": hid,
                        "policyVersion": "0.1",
                        "consents": {"store_health_profile": True},
                    },
                ).status_code
                == 200
            )
            member = client.post(
                "/members",
                headers=headers,
                json={
                    "householdId": hid,
                    "name": f"Synthetic {label}",
                    "age": 30,
                },
            )
            assert member.status_code == 201, member.text
            users.append(
                {
                    "session": session,
                    "headers": headers,
                    "hid": hid,
                    "mid": member.json()["data"]["memberId"],
                }
            )
        dish = client.get("/dishes?limit=1", headers=users[0]["headers"]).json()[
            "data"
        ][0]
        yield client, db, users, dish["dishId"]


def manual(client, user, dish_id):
    response = client.post(
        "/meals",
        headers=user["headers"],
        json={
            "householdId": user["hid"],
            "memberIds": [user["mid"]],
            "items": [{"dishId": dish_id, "grams": 100}],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def revoke(client, user):
    assert (
        client.put(
            "/consents",
            headers=user["headers"],
            json={
                "householdId": user["hid"],
                "policyVersion": "0.1",
                "consents": {"store_health_profile": False},
            },
        ).status_code
        == 200
    )


def health_storage_snapshot(db):
    return {
        table: sorted(db.execute(f"SELECT * FROM {table}").fetchall(), key=repr)
        for table in ("HOUSEHOLD", "MEMBER", "CONSENT", "CONSENT_HISTORY")
    }


def test_cross_session_read_update_delete_and_nested_ids(audit_context):
    client, db, (owner, other), dish = audit_context
    meal = manual(client, owner, dish)
    meal_id, item = meal["mealId"], meal["items"][0]["itemId"]
    assessment = client.post(
        f"/meals/{meal_id}/assessments",
        headers=owner["headers"],
        json={"memberIds": [owner["mid"]]},
    )
    assert assessment.status_code == 200
    assessment_id = assessment.json()["data"]["assessments"][0]["assessmentId"]
    plan_id = db.execute(
        "INSERT INTO MENU_PLAN (member_id, start_date) VALUES (%s, '2026-12-05')",
        (owner["mid"],),
    ).lastrowid
    plan_item = db.execute(
        "INSERT INTO MENU_ITEM (menu_plan_id, food_id, meal_type, portion_g) "
        "VALUES (%s, %s, 'lunch', 100)",
        (plan_id, dish),
    ).lastrowid
    attempts = [
        ("GET", f"/households/{owner['hid']}", None),
        ("GET", f"/household?householdId={owner['hid']}", None),
        (
            "POST",
            f"/households/{owner['hid']}/members",
            {"name": "Intruder", "age": 31},
        ),
        ("GET", f"/members?householdId={owner['hid']}", None),
        (
            "POST",
            "/members",
            {"householdId": owner["hid"], "name": "Intruder", "age": 31},
        ),
        ("GET", f"/profiles/{owner['mid']}", None),
        ("PUT", f"/profiles/{owner['mid']}", {"name": "Intruder", "age": 31}),
        ("DELETE", f"/profiles/{owner['mid']}", None),
        ("GET", f"/consents?householdId={owner['hid']}", None),
        (
            "PUT",
            "/consents",
            {
                "householdId": owner["hid"],
                "policyVersion": "0.1",
                "consents": {"store_health_profile": False},
            },
        ),
        (
            "POST",
            "/meals",
            {"householdId": owner["hid"], "items": [{"dishId": dish, "grams": 100}]},
        ),
        (
            "POST",
            "/meals",
            {
                "householdId": other["hid"],
                "memberIds": [owner["mid"]],
                "items": [{"dishId": dish, "grams": 100}],
            },
        ),
        ("GET", f"/meals?memberId={owner['mid']}", None),
        ("GET", f"/meals/{meal_id}", None),
        ("PATCH", f"/meals/{meal_id}/items/{item}", {"grams": 200}),
        ("POST", f"/meals/{meal_id}/items", {"dishId": dish, "grams": 200}),
        ("DELETE", f"/meals/{meal_id}/items/{item}", None),
        ("DELETE", f"/meals/{meal_id}", None),
        ("GET", f"/meals/{meal_id}/assessments", None),
        ("POST", f"/meals/{meal_id}/assessments", {"memberIds": [other["mid"]]}),
        ("POST", f"/meals/{meal_id}/confirm", {"eatenBy": [owner["mid"]]}),
        ("POST", f"/meals/{meal_id}/undo", {"steps": 1}),
        ("POST", f"/assessments/{assessment_id}/explain", {"maxWords": 100}),
        ("GET", f"/menu-plans/{plan_id}", None),
        (
            "PATCH",
            f"/menu-plans/{plan_id}/items/{plan_item}",
            {"dishId": dish, "grams": 200},
        ),
        ("PUT", f"/menu-plans/{plan_id}/items/{plan_item}/lock", {"locked": True}),
        ("POST", f"/menu-plans/{plan_id}/undo", {"steps": 1}),
        ("POST", f"/menu-plans/{plan_id}/validate", None),
        ("GET", f"/menu-plans/{plan_id}/export?format=html", None),
        ("DELETE", f"/menu-plans/{plan_id}", None),
    ]
    for method, path, payload in attempts:
        result = client.request(method, path, headers=other["headers"], json=payload)
        assert result.status_code == 404, (
            method,
            path,
            result.status_code,
            result.text,
        )
    own_meal = manual(client, other, dish)
    mixed = client.patch(
        f"/meals/{own_meal['mealId']}/items/{item}",
        headers=other["headers"],
        json={"grams": 200},
    )
    assert mixed.status_code == 404
    assert meal_id not in [
        row["mealId"]
        for row in client.get("/meals?status=all", headers=other["headers"]).json()[
            "data"
        ]
    ]
    assert (
        client.get(f"/profiles/{owner['mid']}", headers=owner["headers"]).json()["name"]
        == "Synthetic A"
    )
    assert (
        client.get(f"/meals/{meal_id}", headers=owner["headers"]).json()["data"][
            "items"
        ][0]["grams"]
        == 100
    )
    assert db.execute(
        "SELECT menu_plan_id FROM MENU_PLAN WHERE menu_plan_id=%s", (plan_id,)
    ).fetchone()


def test_session_hash_and_modern_consent_fail_closed(audit_context):
    client, db, (owner, _), dish = audit_context
    raw = owner["session"]["token"]
    row = db.execute(
        "SELECT token_hash FROM SESSION WHERE session_id=%s",
        (owner["session"]["session_id"],),
    ).fetchone()
    assert row["token_hash"] == hashlib.sha256(raw.encode()).hexdigest()
    assert (
        client.get(
            "/meals", headers={"Authorization": "Bearer invalid-test-token"}
        ).status_code
        == 401
    )
    revoke(client, owner)
    for path, payload in [
        ("/members", {"householdId": owner["hid"], "name": "Denied", "age": 30}),
        (
            "/meals",
            {"householdId": owner["hid"], "items": [{"dishId": dish, "grams": 100}]},
        ),
    ]:
        result = client.post(path, headers=owner["headers"], json=payload)
        assert result.status_code == 403
        assert result.json()["error"]["code"] == "CONSENT_REQUIRED"


def test_release_requires_consent_for_legacy_profile_creation(audit_context):
    client, db, (owner, _), _ = audit_context
    before = health_storage_snapshot(db)
    result = client.post(
        "/profiles",
        headers=owner["headers"],
        json={
            "household_name": "No consent audit",
            "members": [{"name": "Synthetic", "age": 30}],
        },
    )
    assert result.status_code == 403, (
        "Legacy profile creation stores health data without consent"
    )
    assert result.json()["error"]["code"] == "CONSENT_REQUIRED"
    assert health_storage_snapshot(db) == before


def test_release_requires_consent_for_legacy_household_member(audit_context):
    client, db, (owner, _), _ = audit_context
    revoke(client, owner)
    before = health_storage_snapshot(db)
    result = client.post(
        f"/households/{owner['hid']}/members",
        headers=owner["headers"],
        json={"name": "Denied", "age": 30},
    )
    assert result.status_code == 403, "Legacy member creation bypasses revoked consent"
    assert result.json()["error"]["code"] == "CONSENT_REQUIRED"
    assert health_storage_snapshot(db) == before


def test_release_requires_consent_for_profile_update_after_revoke(audit_context):
    client, db, (owner, _), _ = audit_context
    revoke(client, owner)
    before = health_storage_snapshot(db)
    result = client.put(
        f"/profiles/{owner['mid']}",
        headers=owner["headers"],
        json={"name": "Changed after revoke", "age": 31},
    )
    assert result.status_code == 403, (
        "Profile update stores health data after consent revocation"
    )
    assert result.json()["error"]["code"] == "CONSENT_REQUIRED"
    assert health_storage_snapshot(db) == before


def test_manual_meal_with_insufficient_evidence_survives_commit(audit_context):
    client, db, (owner, _), dish = audit_context
    meal = manual(client, owner, dish)
    mid = meal["mealId"]
    assert meal["status"] == "draft"
    db.execute("DELETE FROM NUTRITION_RULE")  # disposable database only
    result = client.post(
        f"/meals/{mid}/assessments",
        headers=owner["headers"],
        json={"memberIds": [owner["mid"]]},
    )
    assert result.json()["data"]["assessments"][0]["level"] == "NUTRITION_SUMMARY"
    confirmed = client.post(
        f"/meals/{mid}/confirm",
        headers=owner["headers"],
        json={"eatenBy": [owner["mid"]]},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["data"]["journalEntries"][0]["level"] == "NUTRITION_SUMMARY"
    db._connection.commit()  # isolated instance, demonstrates actual persistence
    assert (
        client.get(f"/meals/{mid}", headers=owner["headers"]).json()["data"]["status"]
        == "confirmed"
    )
    assert any(
        row["mealId"] == mid
        for row in client.get("/meals", headers=owner["headers"]).json()[
            "data"
        ]
    )


def test_recorded_nutrition_locks_meal_edits(audit_context):
    client, db, (owner, _), dish = audit_context
    # Test fixture only; does NOT establish valid clinical rules for deployed catalog.
    db.execute("DELETE FROM NUTRITION_RULE")
    db.execute(
        "INSERT INTO NUTRITION_RULE (rule_type,subject,severity,ruleset_version,"
        "source_name,source_url,verified) VALUES ('general','nutrition','GREEN',"
        "'synthetic-test','SYNTHETIC TEST ONLY','https://example.invalid/test-only',TRUE)"
    )
    meal = manual(client, owner, dish)
    mid = meal["mealId"]
    assessed = client.post(
        f"/meals/{mid}/assessments",
        headers=owner["headers"],
        json={"memberIds": [owner["mid"]]},
    )
    assert assessed.json()["data"]["assessments"][0]["level"] == "NUTRITION_SUMMARY"
    confirmed = client.post(
        f"/meals/{mid}/confirm",
        headers=owner["headers"],
        json={"eatenBy": [owner["mid"]]},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["data"]["status"] == "confirmed"
    assert (
        client.patch(
            f"/meals/{mid}/items/{meal['items'][0]['itemId']}",
            headers=owner["headers"],
            json={"grams": 200},
        ).status_code
        == 409
    )

    assert (
        client.post(
            f"/meals/{mid}/confirm",
            headers=owner["headers"],
            json={"eatenBy": [owner["mid"]]},
        ).status_code
        == 409
    )


@pytest.mark.parametrize("operation", ["legacy_member", "update_profile"])
def test_missing_consent_denies_without_any_health_storage_write(
    audit_context, operation
):
    client, db, (owner, _), _ = audit_context
    # Simulates a legacy row with no consent record, in the disposable DB only.
    db.execute("DELETE FROM CONSENT WHERE household_id = %s", (owner["hid"],))
    before = health_storage_snapshot(db)
    if operation == "legacy_member":
        result = client.post(
            f"/households/{owner['hid']}/members",
            headers=owner["headers"],
            json={"name": "Must not persist", "age": 31},
        )
    else:
        result = client.put(
            f"/profiles/{owner['mid']}",
            headers=owner["headers"],
            json={"name": "Must not change", "age": 31},
        )
    assert result.status_code == 403
    assert result.json()["error"]["code"] == "CONSENT_REQUIRED"
    assert health_storage_snapshot(db) == before


def test_regrant_restores_valid_legacy_writes(audit_context):
    client, db, (owner, _), _ = audit_context
    revoke(client, owner)
    assert (
        client.put(
            "/consents",
            headers=owner["headers"],
            json={
                "householdId": owner["hid"],
                "policyVersion": "0.1",
                "consents": {"store_health_profile": True},
            },
        ).status_code
        == 200
    )
    created = client.post(
        f"/households/{owner['hid']}/members",
        headers=owner["headers"],
        json={"name": "Consented synthetic member", "age": 31},
    )
    assert created.status_code == 201
    updated = client.put(
        f"/profiles/{owner['mid']}",
        headers=owner["headers"],
        json={"name": "Consented update", "age": 32},
    )
    assert updated.status_code == 200
    row = db.execute(
        "SELECT full_name, age FROM MEMBER WHERE member_id = %s", (owner["mid"],)
    ).fetchone()
    assert row == {"full_name": "Consented update", "age": 32}


def test_logged_nutrition_ignores_legacy_hard_rules(audit_context):
    client, db, (owner, _), dish = audit_context
    # State-machine fixtures only; never import these rules/allergen claims to cloud.
    db.execute("DELETE FROM NUTRITION_RULE")
    for kind, subject in [("general", "nutrition"), ("allergy", "peanut")]:
        db.execute(
            "INSERT INTO NUTRITION_RULE (rule_type, subject, severity, "
            "ruleset_version, source_name, source_url, verified) "
            "VALUES (%s,%s,'RED','synthetic-test',"
            "'SYNTHETIC TEST ONLY','https://example.invalid/test-only',TRUE)",
            (kind, subject),
        )
    db.execute(
        "UPDATE MEMBER SET allergies = %s WHERE member_id = %s",
        ('["peanut"]', owner["mid"]),
    )
    db.execute(
        "UPDATE FOOD_ITEM SET allergen_verified = TRUE, allergen_codes = %s "
        "WHERE food_id = %s",
        ('["peanut"]', dish),
    )
    meal = manual(client, owner, dish)
    path = f"/meals/{meal['mealId']}"
    assessed = client.post(
        path + "/assessments",
        headers=owner["headers"],
        json={"memberIds": [owner["mid"]]},
    )
    assert assessed.status_code == 200
    summary = assessed.json()["data"]["assessments"][0]
    assert summary["level"] == "NUTRITION_SUMMARY"
    assert summary["hardConstraintsPassed"] is False
    assert summary["reasons"] == []
    confirmed = client.post(
        path + "/confirm", headers=owner["headers"], json={"eatenBy": [owner["mid"]]}
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["data"]["status"] == "confirmed"
    assert confirmed.json()["data"]["journalEntries"][0]["level"] == "NUTRITION_SUMMARY"
    persisted = client.get(path + "/assessments", headers=owner["headers"]).json()[
        "data"
    ]["assessments"][0]
    assert persisted["level"] == "NUTRITION_SUMMARY"
    assert persisted["hardConstraintsPassed"] is False
    assert persisted["reasons"] == []
    entry = next(
        row
        for row in client.get("/meals?status=all", headers=owner["headers"]).json()[
            "data"
        ]
        if row["mealId"] == meal["mealId"]
    )
    assert entry["status"] == "confirmed"
    assert entry["levels"][0]["level"] == "NUTRITION_SUMMARY"

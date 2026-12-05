import pytest
from fastapi.testclient import TestClient

from app.main import app

pytestmark = pytest.mark.integration


def _session(client: TestClient) -> dict[str, str]:
    response = client.post("/sessions")
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['token']}"}


def _consented_member(client, headers, name, member):
    household = client.post("/households", headers=headers, json={"name": name})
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
    created = client.post(
        f"/households/{household_id}/members", headers=headers, json=member
    )
    assert created.status_code == 201
    return created.json()["member_id"]


def test_profile_is_owned_by_session():
    with TestClient(app) as client:
        owner_headers = _session(client)
        payload = {
            "household_name": "Gia đình Demo",
            "members": [
                {
                    "name": "Nguyễn An",
                    "age": 25,
                    "sex": "male",
                    "weight_kg": 65,
                    "height_cm": 170,
                    "conditions": ["diabetes"],
                    "allergies": ["peanut"],
                    "energy_target_kcal": 2200,
                    "texture_requirements": "normal",
                }
            ],
        }

        member_id = _consented_member(
            client, owner_headers, payload["household_name"], payload["members"][0]
        )

        assert (
            client.get(f"/profiles/{member_id}", headers=owner_headers).status_code
            == 200
        )

        other_headers = _session(client)
        assert (
            client.get(f"/profiles/{member_id}", headers=other_headers).status_code
            == 404
        )


def test_profile_requires_session_and_valid_choices():
    with TestClient(app) as client:
        payload = {
            "household_name": "Invalid",
            "members": [
                {
                    "name": "Test",
                    "age": 25,
                    "conditions": ["unsupported-condition"],
                }
            ],
        }
        assert client.post("/profiles", json=payload).status_code == 401

        headers = _session(client)
        assert (
            client.post("/profiles", json=payload, headers=headers).status_code == 422
        )


def test_profile_update_and_delete_keep_session_ownership():
    with TestClient(app) as client:
        owner_headers = _session(client)
        other_headers = _session(client)
        member_id = _consented_member(
            client, owner_headers, "Update test", {"name": "Before", "age": 30}
        )

        denied = client.put(
            f"/profiles/{member_id}",
            json={"name": "Other", "age": 31},
            headers=other_headers,
        )
        assert denied.status_code == 404
        assert denied.json() == {
            "error": {"code": "NOT_FOUND", "message": "Không tìm thấy hồ sơ"}
        }

        updated = client.put(
            f"/profiles/{member_id}",
            json={"name": "After", "age": 31},
            headers=owner_headers,
        )
        assert updated.status_code == 200
        assert updated.json()["name"] == "After"
        assert updated.json()["age"] == 31
        assert (
            client.delete(f"/profiles/{member_id}", headers=other_headers).status_code
            == 404
        )

        deleted = client.delete(f"/profiles/{member_id}", headers=owner_headers)
        assert deleted.status_code == 204
        assert deleted.content == b""
        assert (
            client.get(f"/profiles/{member_id}", headers=owner_headers).status_code
            == 404
        )

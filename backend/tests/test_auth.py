from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import AppException
from app.core.passwords import hash_password, verify_password
from app.dependencies import get_db
from app.main import app

PASSWORD = "Auth test password 2026!"


def test_password_hash_uses_random_salt_and_rejects_wrong_password():
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)
    assert first != second
    assert PASSWORD not in first
    assert verify_password(PASSWORD, first)
    assert not verify_password("wrong", first)
    assert not verify_password(PASSWORD, "malformed")


@pytest.fixture
def client():
    with TestClient(app) as value:
        yield value


def signup(client, **changes):
    payload = {
        "username": "test_" + uuid4().hex,
        "password": PASSWORD,
        "householdName": "Auth test household",
        "termsAccepted": True,
    }
    payload.update(changes)
    response = client.post("/auth/register", json=payload)
    return response, payload


@pytest.mark.integration
def test_register_login_restore_household_and_invalidate_old_token(client):
    created, payload = signup(client)
    assert created.status_code == 201, created.text
    data = created.json()["data"]
    assert data["account"]["role"] == "owner"
    assert created.headers["cache-control"] == "no-store"
    assert "password" not in created.text
    assert "hash" not in created.text
    headers = {"Authorization": f"Bearer {data['token']}"}
    assert (
        client.get(f"/households/{data['householdId']}", headers=headers).status_code
        == 200
    )
    login = client.post(
        "/auth/login",
        json={
            "username": payload["username"].upper(),
            "password": PASSWORD,
        },
    )
    assert login.status_code == 200, login.text
    new = login.json()["data"]
    assert new["householdId"] == data["householdId"]
    assert new["account"]["accountId"] == data["account"]["accountId"]
    assert new["token"] != data["token"]
    assert (
        client.get(f"/households/{data['householdId']}", headers=headers).status_code
        == 401
    )
    assert (
        client.get(
            f"/households/{data['householdId']}",
            headers={
                "Authorization": f"Bearer {new['token']}",
            },
        ).status_code
        == 200
    )
    db = next(app.dependency_overrides[get_db]())
    row = db.execute(
        "SELECT * FROM ACCOUNT WHERE account_id = %s", (data["account"]["accountId"],)
    ).fetchone()
    assert row["password_hash"] != PASSWORD
    assert verify_password(PASSWORD, row["password_hash"])
    assert row["terms_accepted_at"] is not None
    assert row["last_login_at"] is not None
    assert row["failed_login_count"] == 0
    stored = db.execute(
        "SELECT * FROM SESSION WHERE token_hash = %s",
        (sha256(new["token"].encode()).hexdigest(),),
    ).fetchone()
    assert stored["expires_at"] is not None


@pytest.mark.integration
def test_duplicate_username_and_email_are_conflicts(client):
    email = uuid4().hex + "@example.test"
    created, payload = signup(client, email=email)
    assert created.status_code == 201
    assert client.post("/auth/register", json=payload).status_code == 409
    duplicate, _ = signup(client, email=email.upper())
    assert duplicate.status_code == 409
    # Multiple accounts may omit their email.
    assert signup(client)[0].status_code == 201
    assert signup(client)[0].status_code == 201


@pytest.mark.integration
def test_bad_password_counter_lock_and_expiry_are_persistent(client):
    created, payload = signup(client)
    assert created.status_code == 201
    account_id = created.json()["data"]["account"]["accountId"]
    wrong = {"username": payload["username"], "password": "wrong"}
    db = next(app.dependency_overrides[get_db]())
    for count in range(1, 6):
        response = client.post("/auth/login", json=wrong)
        assert response.status_code == (429 if count == 5 else 401)
        assert (
            db.execute(
                "SELECT failed_login_count FROM ACCOUNT WHERE account_id = %s",
                (account_id,),
            ).fetchone()["failed_login_count"]
            == count
        )
    correct = {**wrong, "password": PASSWORD}
    response = client.post("/auth/login", json=correct)
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    db.execute(
        "UPDATE ACCOUNT SET locked_until = %s WHERE account_id = %s",
        (datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=1), account_id),
    )
    response = client.post("/auth/login", json=correct)
    assert response.status_code == 200, response.text
    row = db.execute(
        "SELECT * FROM ACCOUNT WHERE account_id = %s", (account_id,)
    ).fetchone()
    assert row["failed_login_count"] == 0 and row["locked_until"] is None


@pytest.mark.integration
def test_expired_token_disabled_account_and_cross_household_access(client):
    created, payload = signup(client)
    data = created.json()["data"]
    other, _ = signup(client)
    headers = {"Authorization": f"Bearer {data['token']}"}
    assert (
        client.get(
            f"/households/{other.json()['data']['householdId']}", headers=headers
        ).status_code
        == 404
    )
    db = next(app.dependency_overrides[get_db]())
    db.execute(
        "UPDATE SESSION SET expires_at = %s WHERE token_hash = %s",
        (
            datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=1),
            sha256(data["token"].encode()).hexdigest(),
        ),
    )
    assert (
        client.get(f"/households/{data['householdId']}", headers=headers).status_code
        == 401
    )
    login = client.post(
        "/auth/login", json={"username": payload["username"], "password": PASSWORD}
    )
    assert login.status_code == 200
    db.execute(
        "UPDATE ACCOUNT SET is_active = FALSE WHERE account_id = %s",
        (data["account"]["accountId"],),
    )
    assert (
        client.get(
            f"/households/{data['householdId']}",
            headers={"Authorization": f"Bearer {login.json()['data']['token']}"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/auth/login", json={"username": payload["username"], "password": PASSWORD}
        ).status_code
        == 401
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"password": "too-short"},
        {"termsAccepted": False},
        {"email": "bad-email"},
        {"role": "owner"},
        {"householdId": 1},
        {"username": "not valid"},
        {"householdName": "   "},
    ],
)
def test_validation_never_echoes_passwords(changes, client):
    # Reject before opening a database connection.
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: None
    try:
        response, _ = signup(client, **changes)
        assert response.status_code == 422
        assert PASSWORD not in response.text
        assert '"input"' not in response.text
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


@pytest.mark.integration
def test_unknown_username_is_rejected(client):
    response = client.post(
        "/auth/login", json={"username": uuid4().hex, "password": PASSWORD}
    )
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


@pytest.mark.parametrize(
    "endpoint,status,committed",
    [
        ("login", 401, True),
        ("login", 429, True),
        ("register", 409, False),
    ],
)
def test_request_transaction_commits_failed_login_but_rolls_back_registration(
    monkeypatch, endpoint, status, committed
):
    outcomes = []

    class Transaction:
        def __enter__(self):
            return self

        def __exit__(self, kind, *_args):
            outcomes.append(kind is None)

    def fail(*_args):
        raise AppException("TEST_ERROR", "Test error", status)

    monkeypatch.setattr("app.dependencies.get_connection", Transaction)
    monkeypatch.setattr(f"app.services.auth_service.{endpoint}", fail)
    with TestClient(app) as client:
        response = client.post(
            f"/auth/{endpoint}",
            json={
                "username": "test_user",
                "password": PASSWORD,
                **({"termsAccepted": True} if endpoint == "register" else {}),
            },
        )
    assert response.status_code == status
    assert outcomes == [committed]


@pytest.mark.integration
@pytest.mark.parametrize("method", ["email", "phone"])
def test_register_and_login_with_contact_without_username(client, method):
    contact = (
        uuid4().hex + "@example.test"
        if method == "email"
        else "09" + str(int(uuid4().hex[:8], 16)).zfill(10)[-8:]
    )
    field = "email" if method == "email" else "phoneNumber"
    response = client.post(
        "/auth/register",
        json={
            field: contact,
            "password": PASSWORD,
            "termsAccepted": True,
            "householdName": "Contact test family",
        },
    )
    assert response.status_code == 201, response.text
    data = response.json()["data"]
    expected = contact if method == "email" else "+84" + contact[1:]
    assert data["account"][field] == expected
    login = client.post(
        "/auth/login", json={"identifier": contact.upper(), "password": PASSWORD}
    )
    assert login.status_code == 200, login.text
    assert login.json()["data"]["householdId"] == data["householdId"]
    repeated = client.post(
        "/auth/register",
        json={field: expected, "password": PASSWORD, "termsAccepted": True},
    )
    assert repeated.status_code == 409
    if method == "phone":
        assert (
            client.post(
                "/auth/login", json={"identifier": expected, "password": PASSWORD}
            ).status_code
            == 200
        )


@pytest.mark.parametrize("phone", ["abc", "123", "+", "09012345678901234567890"])
def test_invalid_phone_is_rejected_before_database_access(phone, client):
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = lambda: None
    try:
        response = client.post(
            "/auth/register",
            json={"phoneNumber": phone, "password": PASSWORD, "termsAccepted": True},
        )
        assert response.status_code == 422
        assert PASSWORD not in response.text
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous

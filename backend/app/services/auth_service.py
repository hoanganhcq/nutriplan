import math
import secrets
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from mysql.connector import IntegrityError

from app.core.config import settings
from app.core.exceptions import AppException
from app.core.passwords import hash_password, verify_password
from app.repositories import (
    account_repository,
    household_repository,
    session_repository,
)

DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


def _issue_token(db, session_id):
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(seconds=settings.auth_token_ttl_seconds)
    session_repository.rotate(
        db, session_id, sha256(token.encode()).hexdigest(), expires.replace(tzinfo=None)
    )
    return token, expires


def _response(account, token, expires):
    return {
        "data": {
            "account": {
                "accountId": account["account_id"],
                "username": account["username"],
                "displayName": account.get("display_name"),
                "email": account.get("email"),
                "phoneNumber": account.get("phone_number"),
                "role": account["role"],
            },
            "token": token,
            "tokenType": "bearer",
            "expiresAt": expires,
            "householdId": account["household_id"],
            "name": account["household_name"],
        }
    }


def register(db, payload):
    if payload.policy_version != settings.auth_policy_version:
        raise AppException(
            "POLICY_VERSION_MISMATCH", "Phiên bản điều khoản không hợp lệ", 422
        )
    hashed = hash_password(payload.password.get_secret_value())
    if payload.username is None:
        payload = payload.model_copy(
            update={"username": "user_" + secrets.token_hex(12)}
        )
    try:
        session_id = session_repository.create(
            db, sha256(secrets.token_bytes(32)).hexdigest()
        )
        household_name = (
            payload.household_name or payload.display_name or payload.username
        )
        household_id = household_repository.create(db, session_id, household_name)
        account_id = account_repository.create(db, household_id, payload, hashed)
    except IntegrityError as error:
        if error.errno != 1062:
            raise
        raise AppException(
            "ACCOUNT_EXISTS",
            "Tên đăng nhập, email hoặc số điện thoại đã được sử dụng",
            409,
        ) from error
    token, expires = _issue_token(db, session_id)
    return _response(
        {
            "account_id": account_id,
            "username": payload.username,
            "display_name": payload.display_name,
            "email": payload.email,
            "phone_number": payload.phone_number,
            "role": "owner",
            "household_id": household_id,
            "household_name": household_name,
        },
        token,
        expires,
    )


def _locked(until, now):
    remaining = max(1, math.ceil((until - now).total_seconds()))
    return AppException(
        "ACCOUNT_LOCKED",
        "Tài khoản tạm khóa do đăng nhập sai nhiều lần",
        429,
        details={"retryAfter": remaining},
    )


def login(db, payload):
    identifier = payload.username or payload.identifier
    kind = "username"
    if payload.identifier:
        kind = (
            "email"
            if "@" in identifier
            else "phone_number"
            if identifier.startswith("+")
            else "username"
        )
    account = account_repository.find_for_login(db, identifier, kind)
    now = datetime.now(UTC).replace(tzinfo=None)
    if not account:
        verify_password(payload.password.get_secret_value(), DUMMY_HASH)
        raise AppException(
            "INVALID_CREDENTIALS", "Tên đăng nhập hoặc mật khẩu không đúng", 401
        )
    if not account["is_active"]:
        raise AppException(
            "INVALID_CREDENTIALS", "Tên đăng nhập hoặc mật khẩu không đúng", 401
        )
    locked_until = account.get("locked_until")
    if locked_until and locked_until > now:
        raise _locked(locked_until, now)
    if not verify_password(
        payload.password.get_secret_value(), account["password_hash"]
    ):
        count = (0 if locked_until else account["failed_login_count"]) + 1
        until = (
            now + timedelta(seconds=settings.auth_lock_seconds)
            if count >= settings.auth_max_failures
            else None
        )
        account_repository.record_failure(db, account["account_id"], count, until)
        if until:
            raise _locked(until, now)
        raise AppException(
            "INVALID_CREDENTIALS", "Tên đăng nhập hoặc mật khẩu không đúng", 401
        )
    account_repository.record_success(db, account["account_id"])
    token, expires = _issue_token(db, account["session_id"])
    return _response(account, token, expires)

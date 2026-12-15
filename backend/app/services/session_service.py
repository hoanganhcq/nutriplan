import secrets
from datetime import UTC, datetime
from hashlib import sha256

from app.core.exceptions import AppException
from app.repositories import account_repository, session_repository


def create_session(db):
    token = secrets.token_urlsafe(32)
    token_hash = sha256(token.encode("utf-8")).hexdigest()
    session_id = session_repository.create(db, token_hash)
    return {"session_id": session_id, "token": token}


def get_current_session(db, token: str):
    token_hash = sha256(token.encode("utf-8")).hexdigest()
    session = session_repository.find_by_token_hash(db, token_hash)
    if not session:
        raise AppException("UNAUTHORIZED", "Phiên không hợp lệ", 401)
    expires = session.get("expires_at")
    if expires is not None:
        account = account_repository.find_by_session(db, session["session_id"])
        if (
            expires <= datetime.now(UTC).replace(tzinfo=None)
            or not account
            or not account["is_active"]
        ):
            raise AppException(
                "UNAUTHORIZED", "Phiên đã hết hạn hoặc tài khoản bị vô hiệu hóa", 401
            )
    return session

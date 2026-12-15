from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse

from app.core.exceptions import AppException
from app.dependencies import database_transaction, get_current_session
from app.repositories import session_repository
from app.schemas.auth import AuthResponse, Credentials, RegisterInput
from app.schemas.error import ErrorResponse
from app.services import auth_service

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
    responses={code: {"model": ErrorResponse} for code in (401, 409, 422, 429)},
)


@router.post("/register", status_code=201, response_model=AuthResponse)
def register(payload: RegisterInput, response: Response, db=database_transaction):
    response.headers["Cache-Control"] = "no-store"
    return auth_service.register(db, payload)


@router.post("/login", response_model=AuthResponse)
def login(payload: Credentials, response: Response, db=database_transaction):
    response.headers["Cache-Control"] = "no-store"
    try:
        return auth_service.login(db, payload)
    except AppException as error:
        if error.status_code not in {401, 429}:
            raise
        # Return normally so get_db commits the failed-attempt counter/lock.
        body = {"code": error.code, "message": error.message}
        headers = {"Cache-Control": "no-store"}
        if error.details:
            body["details"] = error.details
            headers["Retry-After"] = str(error.details["retryAfter"])
        return JSONResponse(
            {"error": body}, status_code=error.status_code, headers=headers
        )


@router.post("/logout", status_code=204)
def logout(session=Depends(get_current_session), db=database_transaction):
    session_repository.expire(db, session["session_id"], session["token_hash"])
    return Response(status_code=204, headers={"Cache-Control": "no-store"})

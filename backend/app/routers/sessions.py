from fastapi import APIRouter, status

from app.dependencies import database_transaction
from app.services import session_service

router = APIRouter(prefix="/sessions", tags=["Sessions"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_session(db=database_transaction):
    return session_service.create_session(db)

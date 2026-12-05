"""Endpoints for the signed-in user's own account."""

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import Connection, text

from app.core.auth import get_current_user_id
from app.db.session import user_transaction
from app.modules.accounts import initialize_user, require_active_account
from app.modules.dashboard import load_summary

router = APIRouter(prefix="/api/me", tags=["me"])


class MeResponse(BaseModel):
    user_id: UUID
    account_state: str
    full_name: str | None
    timezone: str


class SummaryResponse(BaseModel):
    jobs: dict[str, int]
    applications: dict[str, int]


def _load_me(conn: Connection, user_id: UUID) -> MeResponse:
    row = conn.execute(
        text(
            "SELECT a.user_id, a.account_state, p.full_name, p.timezone "
            "FROM jobpilot.app_users a "
            "JOIN jobpilot.profiles p ON p.user_id = a.user_id "
            "WHERE a.user_id = :u"
        ),
        {"u": user_id},
    ).mappings().one()
    return MeResponse(**row)


@router.post("/initialize", response_model=MeResponse)
def initialize_me(user_id: UUID = Depends(get_current_user_id)) -> MeResponse:
    """Create the user's app records after sign-in (safe to repeat)."""
    with user_transaction(user_id) as conn:
        initialize_user(conn, user_id)
        return _load_me(conn, user_id)


@router.get("", response_model=MeResponse)
def get_me(user_id: UUID = Depends(get_current_user_id)) -> MeResponse:
    """Return the signed-in user's account summary."""
    with user_transaction(user_id) as conn:
        require_active_account(conn, user_id)
        return _load_me(conn, user_id)


@router.get("/summary", response_model=SummaryResponse)
def get_summary(user_id: UUID = Depends(get_current_user_id)) -> SummaryResponse:
    """Counts of the user's jobs and applications for the dashboard."""
    with user_transaction(user_id) as conn:
        require_active_account(conn, user_id)
        return SummaryResponse(**load_summary(conn, user_id))
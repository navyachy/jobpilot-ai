"""The signed-in user's profile and AI consent."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.auth import get_current_user_id
from app.modules import profile as profile_service
from app.modules.accounts import active_user_transaction

router = APIRouter(prefix="/api/profile", tags=["profile"])


class ProfileOut(BaseModel):
    full_name: str | None
    headline: str | None
    current_location: str | None
    years_experience: float | None
    notice_period_days: int | None
    timezone: str
    verified_profile: dict
    profile_confirmed_at: datetime | None
    ai_consent: bool
    ai_consent_at: datetime | None


class ConsentUpdate(BaseModel):
    consent: bool


@router.get("", response_model=ProfileOut)
def get_profile(user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        return profile_service.load_profile(conn, user_id)


@router.put("/ai-consent", response_model=ProfileOut)
def update_ai_consent(body: ConsentUpdate, user_id: UUID = Depends(get_current_user_id)):
    """Turn AI processing on or off. Off by default (decision DA-12)."""
    with active_user_transaction(user_id) as conn:
        return profile_service.set_ai_consent(conn, user_id, body.consent)
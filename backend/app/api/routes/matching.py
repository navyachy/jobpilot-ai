"""Run job matching for the signed-in user."""

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.ai.provider import get_ai_provider
from app.core.auth import get_current_user_id
from app.modules import matching

router = APIRouter(prefix="/api/matching", tags=["matching"])


class MatchingResult(BaseModel):
    eligibility_checked: int
    eligible: int
    ineligible: int
    fit_assessed: int
    fit_failed: int
    remaining: int
    ai_state: str


@router.post("/run", response_model=MatchingResult)
def run(user_id: UUID = Depends(get_current_user_id)):
    """Check every job's requirements, then assess fit for the next batch (AI, with consent)."""
    return matching.run_matching(user_id, get_ai_provider)
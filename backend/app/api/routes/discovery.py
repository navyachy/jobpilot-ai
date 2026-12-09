"""Run job discovery and check when it last ran."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.core.auth import get_current_user_id
from app.modules import discovery
from app.modules.accounts import active_user_transaction
from app.sources.registry import get_job_sources

router = APIRouter(prefix="/api/discovery", tags=["discovery"])


class RunOut(BaseModel):
    id: UUID
    started_at: datetime
    finished_at: datetime | None
    status: str
    query_summary: str | None
    found_count: int
    new_count: int
    error: str | None


class DiscoveryStatus(BaseModel):
    last_run: RunOut | None
    due: bool
    sources: list[str]


class RunResult(BaseModel):
    run_id: UUID
    status: str
    found: int
    new: int
    already_seen: int
    excluded: int
    off_target: int
    error: str | None


@router.get("/status", response_model=DiscoveryStatus)
def get_status(user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        result = discovery.discovery_status(conn, user_id)
    return {**result, "sources": [source.kind for source in get_job_sources()]}


@router.post("/run", response_model=RunResult)
def run(user_id: UUID = Depends(get_current_user_id)):
    """Search the configured job sources now."""
    try:
        return discovery.run_discovery(user_id, get_job_sources())
    except discovery.DiscoveryNotReady as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(exc)) from None
    except discovery.DiscoveryBusy as exc:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from None
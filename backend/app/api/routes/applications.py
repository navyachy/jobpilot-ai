"""Applications: start from a job, track status, follow-ups."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from app.core.auth import get_current_user_id
from app.modules import applications as service
from app.modules.accounts import active_user_transaction

router = APIRouter(prefix="/api/applications", tags=["applications"])

Status = Literal["preparing", "applied", "assessment", "interview", "offer", "rejected", "withdrawn"]


class ApplicationEvent(BaseModel):
    event_type: str
    from_status: str | None
    to_status: str | None
    actor: str
    occurred_at: datetime


class ApplicationSummary(BaseModel):
    id: UUID
    job_id: UUID
    status: str
    applied_on: date | None
    notes: str | None
    next_follow_up_on: date | None
    created_at: datetime
    updated_at: datetime
    job_title: str
    job_company: str
    job_location: str | None
    job_url: str | None


class ApplicationDetail(ApplicationSummary):
    events: list[ApplicationEvent]
    created: bool = False


class StartApplication(BaseModel):
    job_id: UUID


class ApplicationUpdate(BaseModel):
    status: Status | None = None
    applied_on: date | None = None
    next_follow_up_on: date | None = None
    notes: str | None = Field(default=None, max_length=10000)

    @field_validator("notes", mode="before")
    @classmethod
    def blank_notes_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Application not found")


@router.post("", response_model=ApplicationDetail)
def start_application(body: StartApplication, user_id: UUID = Depends(get_current_user_id)):
    """Start an application for a job, or open the one already in progress."""
    with active_user_transaction(user_id) as conn:
        try:
            application, created = service.start_application(conn, user_id, body.job_id)
        except service.JobNotFound:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Job not found") from None
    return {**application, "created": created}


@router.get("", response_model=list[ApplicationSummary])
def list_applications(user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        return service.list_applications(conn, user_id)


@router.get("/follow-ups", response_model=list[ApplicationSummary])
def follow_ups(user_id: UUID = Depends(get_current_user_id)):
    """Applications whose follow-up date is today or earlier."""
    with active_user_transaction(user_id) as conn:
        return service.follow_ups_due(conn, user_id)


@router.get("/{application_id}", response_model=ApplicationDetail)
def get_application(application_id: UUID, user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        application = service.get_application(conn, user_id, application_id)
    if application is None:
        raise _not_found()
    return application


@router.patch("/{application_id}", response_model=ApplicationDetail)
def update_application(
    application_id: UUID, body: ApplicationUpdate, user_id: UUID = Depends(get_current_user_id)
):
    """Change status, dates or notes. Status changes are recorded in the history."""
    changes = body.model_dump(exclude_unset=True)
    if changes.get("status") is None:
        changes.pop("status", None)
    with active_user_transaction(user_id) as conn:
        application = service.update_application(conn, user_id, application_id, changes)
    if application is None:
        raise _not_found()
    return application
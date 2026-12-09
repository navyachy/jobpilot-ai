"""Applications: start from a job, track status, follow-ups, and application packs."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from app.ai.provider import AIUnavailable, get_ai_provider
from app.core.auth import get_current_user_id
from app.modules import applications as service
from app.modules import packs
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


class PackAnswer(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    answer: str = Field(default="", max_length=1500)


class PackFlag(BaseModel):
    field: str
    sentence: str
    terms: list[str]
    numbers: list[str]


class PackOut(BaseModel):
    summary: str
    cover_letter: str
    answers: list[PackAnswer]
    flags: list[PackFlag]
    placeholders: list[str]
    edited_by_user: bool
    generated_at: datetime
    updated_at: datetime


class PackEdit(BaseModel):
    summary: str = Field(default="", max_length=1500)
    cover_letter: str = Field(default="", max_length=5000)
    answers: list[PackAnswer] = Field(default_factory=list, max_length=5)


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


@router.get("/{application_id}/pack", response_model=PackOut | None)
def get_pack(application_id: UUID, user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        if service.get_application(conn, user_id, application_id) is None:
            raise _not_found()
        return packs.get_pack(conn, user_id, application_id)


@router.post("/{application_id}/pack", response_model=PackOut)
def write_pack(application_id: UUID, user_id: UUID = Depends(get_current_user_id)):
    """Draft the pack with AI (consent required), then review every sentence."""
    with active_user_transaction(user_id) as conn:
        ctx = packs.load_pack_context(conn, user_id, application_id)
        if ctx is None:
            raise _not_found()
        if not ctx["profile"]["ai_consent"]:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                detail="Turn on AI assistance on your Profile page to write an application pack.",
            )
        if not ctx["profile"]["profile_confirmed_at"] or not ctx["has_facts"]:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail="Save your profile with your skills and experience first. "
                       "The pack is written only from it.",
            )
    try:
        raw = get_ai_provider().generate_json(
            task="application_pack",
            instructions=packs.PACK_INSTRUCTIONS,
            data=packs.pack_data(ctx),
            schema=packs.PACK_SCHEMA,
        )
    except AIUnavailable:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI is busy right now. Try again in a minute.",
        ) from None
    pack = packs.review_pack(packs.clean_pack(raw), packs.allowed_text(ctx))
    with active_user_transaction(user_id) as conn:
        return packs.save_pack(conn, user_id, application_id, pack, edited=False)


@router.put("/{application_id}/pack", response_model=PackOut)
def edit_pack(application_id: UUID, body: PackEdit, user_id: UUID = Depends(get_current_user_id)):
    """Save the user's own edits. They are re-checked the same way."""
    with active_user_transaction(user_id) as conn:
        ctx = packs.load_pack_context(conn, user_id, application_id)
        if ctx is None:
            raise _not_found()
        pack = packs.review_pack(body.model_dump(), packs.allowed_text(ctx))
        return packs.save_pack(conn, user_id, application_id, pack, edited=True)
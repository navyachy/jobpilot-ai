"""Job entry, decisions, and clean-up."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import Connection

from app.core.auth import get_current_user_id
from app.modules import applications
from app.modules import jobs as job_service
from app.modules import matching
from app.modules.accounts import active_user_transaction

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

WorkMode = Literal["remote", "hybrid", "onsite"]
SalaryPeriod = Literal["year", "month", "hour"]
Decision = Literal["undecided", "saved", "rejected"]


def _blank_to_none(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


class JobCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=300)
    company: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=1, max_length=100_000)
    location: str | None = Field(default=None, max_length=200)
    work_mode: WorkMode | None = None
    salary_min: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    salary_max: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    salary_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    salary_period: SalaryPeriod | None = None
    source_url: str | None = Field(default=None, max_length=2048, pattern=r"^https?://\S+$")
    source_name: str | None = Field(default=None, max_length=200)

    @field_validator("location", "source_url", "source_name", "work_mode",
                     "salary_period", mode="before")
    @classmethod
    def blank_optional_to_none(cls, value):
        return _blank_to_none(value)

    @field_validator("salary_currency", mode="before")
    @classmethod
    def uppercase_currency(cls, value):
        value = _blank_to_none(value)
        return value.upper() if isinstance(value, str) else value

    @model_validator(mode="after")
    def salary_range_is_ordered(self):
        if self.salary_min is not None and self.salary_max is not None:
            if self.salary_min > self.salary_max:
                raise ValueError("salary_min must not be greater than salary_max")
        return self


class DecisionUpdate(BaseModel):
    decision: Decision
    rejection_reason: str | None = Field(default=None, max_length=1000)

    @field_validator("rejection_reason", mode="before")
    @classmethod
    def blank_reason_to_none(cls, value):
        return _blank_to_none(value)


class JobSummary(BaseModel):
    id: UUID
    title: str
    company: str
    location: str | None
    work_mode: str | None
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    salary_period: str | None
    source_name: str | None
    decision: str
    duplicate_of_job_id: UUID | None
    created_at: datetime
    source_kind: str
    posted_at: datetime | None
    description_is_partial: bool
    eligibility: str | None = None
    fit: str | None = None
    fit_score: int | None = None


class AssessmentOut(BaseModel):
    eligibility: str
    eligibility_reasons: list[str]
    eligibility_notes: list[str]
    fit: str
    fit_score: int | None
    fit_summary: str | None
    matched: list[dict]
    gaps: list[dict]
    removed_unsupported: int
    ai_status: str
    assessed_at: datetime


class JobDetail(JobSummary):
    description: str
    source_url: str | None
    rejection_reason: str | None
    updated_at: datetime
    assessment: AssessmentOut | None = None
    application_id: UUID | None = None


class ClearResult(BaseModel):
    deleted: int


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Job not found")


def _with_extras(conn: Connection, user_id: UUID, job: dict | None) -> dict | None:
    if job is not None:
        job["assessment"] = matching.get_assessment(conn, user_id, job["id"])
        job["application_id"] = applications.active_application_for_job(conn, user_id, job["id"])
    return job


@router.post("", response_model=JobDetail, status_code=status.HTTP_201_CREATED)
def create_job(body: JobCreate, user_id: UUID = Depends(get_current_user_id)):
    """Add a job manually. Likely duplicates are flagged, never merged."""
    with active_user_transaction(user_id) as conn:
        return job_service.create_job(conn, user_id, body.model_dump())


@router.get("", response_model=list[JobSummary])
def list_jobs(decision: Decision | None = None, user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        return job_service.list_jobs(conn, user_id, decision)


@router.post("/clear-unreviewed", response_model=ClearResult)
def clear_unreviewed(user_id: UUID = Depends(get_current_user_id)):
    """Remove discovered jobs not yet reviewed. Saved, passed and manual jobs stay."""
    with active_user_transaction(user_id) as conn:
        return {"deleted": job_service.clear_unreviewed(conn, user_id)}


@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: UUID, user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        job = _with_extras(conn, user_id, job_service.get_job(conn, user_id, job_id))
    if job is None:
        raise _not_found()
    return job


@router.patch("/{job_id}/decision", response_model=JobDetail)
def update_decision(
    job_id: UUID, body: DecisionUpdate, user_id: UUID = Depends(get_current_user_id)
):
    """Save, reject (with an optional reason), or reset a job."""
    reason = body.rejection_reason if body.decision == "rejected" else None
    with active_user_transaction(user_id) as conn:
        job = _with_extras(
            conn, user_id, job_service.set_decision(conn, user_id, job_id, body.decision, reason)
        )
    if job is None:
        raise _not_found()
    return job


@router.delete("/{job_id}/duplicate-flag", response_model=JobDetail)
def clear_duplicate_flag(job_id: UUID, user_id: UUID = Depends(get_current_user_id)):
    """The user confirms this job is not a duplicate."""
    with active_user_transaction(user_id) as conn:
        job = _with_extras(conn, user_id, job_service.clear_duplicate_flag(conn, user_id, job_id))
    if job is None:
        raise _not_found()
    return job


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: UUID, user_id: UUID = Depends(get_current_user_id)) -> Response:
    with active_user_transaction(user_id) as conn:
        result = job_service.delete_job(conn, user_id, job_id)
    if result == "not_found":
        raise _not_found()
    if result == "has_applications":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="This job has applications. Withdraw or delete them first.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
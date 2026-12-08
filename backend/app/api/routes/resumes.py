"""Resume upload (text only), versions, and AI profile suggestions."""

from datetime import datetime
from pathlib import PurePath
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel

from app.ai.provider import AIUnavailable, get_ai_provider
from app.core.auth import get_current_user_id
from app.modules import resumes as resume_service
from app.modules.accounts import active_user_transaction
from app.modules.profile_suggest import suggest_profile
from app.modules.resume_text import MAX_UPLOAD_BYTES, ResumeFileError, extract_resume_text

router = APIRouter(prefix="/api/resumes", tags=["resumes"])


class ResumeSummary(BaseModel):
    id: UUID
    label: str
    original_filename: str | None
    file_type: str
    is_primary: bool
    suggestion_status: str
    char_count: int
    created_at: datetime


class ResumeDetail(ResumeSummary):
    content_text: str
    suggested_profile: dict | None
    updated_at: datetime


class UploadResult(ResumeDetail):
    truncated: bool = False


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Resume not found")


def _run_suggestion(user_id: UUID, resume_id: UUID, content: str, names: list[str]) -> None:
    """Call the AI outside any database transaction, then store the outcome."""
    try:
        outcome, profile = "ready", suggest_profile(get_ai_provider(), content, names)
    except AIUnavailable:
        outcome, profile = "failed", None
    with active_user_transaction(user_id) as conn:
        resume_service.set_suggestion(conn, user_id, resume_id, outcome, profile)


@router.post("", response_model=UploadResult, status_code=status.HTTP_201_CREATED)
def upload_resume(
    file: UploadFile = File(...),
    label: str | None = Form(default=None),
    user_id: UUID = Depends(get_current_user_id),
):
    """Store the resume's text (the file itself is discarded)."""
    filename = PurePath(file.filename or "resume").name[:255]
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    try:
        extracted = extract_resume_text(filename, data)
    except ResumeFileError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from None
    clean_label = (label or "").strip()[:120] or PurePath(filename).stem[:120] or "Resume"

    with active_user_transaction(user_id) as conn:
        if resume_service.count_resumes(conn, user_id) >= resume_service.RESUME_LIMIT:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail="You can keep up to 3 resumes. Delete one to add another.",
            )
        consent, names = resume_service.ai_settings(conn, user_id)
        resume_id = resume_service.insert_resume(
            conn, user_id,
            label=clean_label,
            original_filename=filename,
            file_type=extracted.file_type,
            content_text=extracted.text,
            suggestion_status="pending" if consent else "not_requested",
        )

    if consent:
        _run_suggestion(user_id, resume_id, extracted.text, names)

    with active_user_transaction(user_id) as conn:
        resume = resume_service.get_resume(conn, user_id, resume_id)
    return {**resume, "truncated": extracted.truncated}


@router.get("", response_model=list[ResumeSummary])
def list_resumes(user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        return resume_service.list_resumes(conn, user_id)


@router.get("/{resume_id}", response_model=ResumeDetail)
def get_resume(resume_id: UUID, user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        resume = resume_service.get_resume(conn, user_id, resume_id)
    if resume is None:
        raise _not_found()
    return resume


@router.post("/{resume_id}/suggestion", response_model=ResumeDetail)
def retry_suggestion(resume_id: UUID, user_id: UUID = Depends(get_current_user_id)):
    """Ask the AI again, e.g. after it was busy."""
    with active_user_transaction(user_id) as conn:
        content = resume_service.get_resume_text(conn, user_id, resume_id)
        if content is None:
            raise _not_found()
        consent, names = resume_service.ai_settings(conn, user_id)
        if not consent:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, detail="Turn on AI suggestions in your profile first."
            )
        resume_service.set_suggestion(conn, user_id, resume_id, "pending", None)

    _run_suggestion(user_id, resume_id, content, names)

    with active_user_transaction(user_id) as conn:
        return resume_service.get_resume(conn, user_id, resume_id)


@router.patch("/{resume_id}/primary", response_model=list[ResumeSummary])
def make_primary(resume_id: UUID, user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        if not resume_service.set_primary(conn, user_id, resume_id):
            raise _not_found()
        return resume_service.list_resumes(conn, user_id)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: UUID, user_id: UUID = Depends(get_current_user_id)) -> Response:
    with active_user_transaction(user_id) as conn:
        if not resume_service.delete_resume(conn, user_id, resume_id):
            raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
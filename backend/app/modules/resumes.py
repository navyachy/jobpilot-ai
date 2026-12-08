"""Resume versions stored as text, and their AI profile suggestions."""

import json
from uuid import UUID

from sqlalchemy import Connection, text

RESUME_LIMIT = 3
SUMMARY_COLUMNS = (
    "id, label, original_filename, file_type, is_primary, suggestion_status, "
    "char_length(content_text) AS char_count, created_at"
)
DETAIL_COLUMNS = f"{SUMMARY_COLUMNS}, content_text, suggested_profile, updated_at"


def count_resumes(conn: Connection, user_id: UUID) -> int:
    return conn.execute(
        text("SELECT count(*) FROM jobpilot.resumes WHERE user_id = :u"), {"u": user_id}
    ).scalar_one()


def ai_settings(conn: Connection, user_id: UUID) -> tuple[bool, list[str]]:
    """The user's AI consent, and names to hide from the AI."""
    row = conn.execute(
        text("SELECT ai_consent, full_name FROM jobpilot.profiles WHERE user_id = :u"),
        {"u": user_id},
    ).one()
    return bool(row.ai_consent), ([row.full_name] if row.full_name else [])


def insert_resume(
    conn: Connection,
    user_id: UUID,
    *,
    label: str,
    original_filename: str,
    file_type: str,
    content_text: str,
    suggestion_status: str,
) -> UUID:
    is_first = count_resumes(conn, user_id) == 0
    return conn.execute(
        text(
            "INSERT INTO jobpilot.resumes (user_id, label, original_filename, file_type, "
            "content_text, is_primary, suggestion_status) "
            "VALUES (:u, :label, :filename, :file_type, :content, :primary, :status) RETURNING id"
        ),
        {
            "u": user_id, "label": label, "filename": original_filename,
            "file_type": file_type, "content": content_text,
            "primary": is_first, "status": suggestion_status,
        },
    ).scalar_one()


def list_resumes(conn: Connection, user_id: UUID) -> list[dict]:
    rows = conn.execute(
        text(f"SELECT {SUMMARY_COLUMNS} FROM jobpilot.resumes WHERE user_id = :u "
             "ORDER BY created_at DESC, id"),
        {"u": user_id},
    ).mappings()
    return [dict(r) for r in rows]


def get_resume(conn: Connection, user_id: UUID, resume_id: UUID) -> dict | None:
    row = conn.execute(
        text(f"SELECT {DETAIL_COLUMNS} FROM jobpilot.resumes WHERE user_id = :u AND id = :id"),
        {"u": user_id, "id": resume_id},
    ).mappings().one_or_none()
    return dict(row) if row else None


def get_resume_text(conn: Connection, user_id: UUID, resume_id: UUID) -> str | None:
    return conn.execute(
        text("SELECT content_text FROM jobpilot.resumes WHERE user_id = :u AND id = :id"),
        {"u": user_id, "id": resume_id},
    ).scalar_one_or_none()


def set_suggestion(
    conn: Connection, user_id: UUID, resume_id: UUID, status: str, profile: dict | None
) -> None:
    conn.execute(
        text("UPDATE jobpilot.resumes SET suggestion_status = :s, "
             "suggested_profile = CAST(:p AS jsonb) WHERE user_id = :u AND id = :id"),
        {
            "s": status,
            "p": json.dumps(profile) if profile is not None else None,
            "u": user_id,
            "id": resume_id,
        },
    )


def set_primary(conn: Connection, user_id: UUID, resume_id: UUID) -> bool:
    params = {"u": user_id, "id": resume_id}
    exists = conn.execute(
        text("SELECT EXISTS (SELECT 1 FROM jobpilot.resumes WHERE user_id = :u AND id = :id)"),
        params,
    ).scalar_one()
    if not exists:
        return False
    # Two statements, because only one primary resume may exist at any moment.
    conn.execute(
        text("UPDATE jobpilot.resumes SET is_primary = false WHERE user_id = :u AND is_primary"),
        params,
    )
    conn.execute(
        text("UPDATE jobpilot.resumes SET is_primary = true WHERE user_id = :u AND id = :id"),
        params,
    )
    return True


def delete_resume(conn: Connection, user_id: UUID, resume_id: UUID) -> bool:
    was_primary = conn.execute(
        text("DELETE FROM jobpilot.resumes WHERE user_id = :u AND id = :id RETURNING is_primary"),
        {"u": user_id, "id": resume_id},
    ).scalar_one_or_none()
    if was_primary is None:
        return False
    if was_primary:
        conn.execute(
            text(
                "UPDATE jobpilot.resumes SET is_primary = true WHERE user_id = :u AND id = "
                "(SELECT id FROM jobpilot.resumes WHERE user_id = :u "
                "ORDER BY created_at DESC, id LIMIT 1)"
            ),
            {"u": user_id},
        )
    return True
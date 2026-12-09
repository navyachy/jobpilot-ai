"""Job records: creation with duplicate flagging, decisions, deletion."""

import re
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import UUID

from sqlalchemy import Connection, text

DETAIL_COLUMNS = (
    "id, title, company, location, work_mode, salary_min, salary_max, salary_currency, "
    "salary_period, description, source_url, source_name, decision, rejection_reason, "
    "duplicate_of_job_id, created_at, updated_at, source_kind, posted_at, description_is_partial"
)
SUMMARY_COLUMNS = (
    "id, title, company, location, work_mode, salary_min, salary_max, salary_currency, "
    "salary_period, source_name, decision, duplicate_of_job_id, created_at, "
    "source_kind, posted_at, description_is_partial"
)
LIST_COLUMNS = ", ".join(f"j.{c.strip()}" for c in SUMMARY_COLUMNS.split(","))

_COMPANY_SUFFIXES = {
    "inc", "llc", "ltd", "limited", "pvt", "private", "corp", "corporation", "co", "plc", "gmbh",
}
_NON_WORD = re.compile(r"[^\w]+")


def normalize_text(value: str) -> str:
    """Lowercase, drop punctuation and collapse spaces."""
    return " ".join(_NON_WORD.sub(" ", value.lower()).split())


def normalize_company(value: str) -> str:
    """Normalise a company name, ignoring endings like 'Pvt Ltd' or 'Inc'."""
    words = normalize_text(value).split()
    while len(words) > 1 and words[-1] in _COMPANY_SUFFIXES:
        words.pop()
    return " ".join(words)


def normalize_url(value: str | None) -> str | None:
    """Compare links without tracking tags, fragments or trailing slashes."""
    if not value:
        return None
    parts = urlsplit(value.strip())
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith("utm_")
    ]
    return urlunsplit((
        parts.scheme.lower(),
        parts.netloc.lower(),
        parts.path.rstrip("/"),
        urlencode(sorted(query)),
        "",
    ))


def find_likely_duplicate(
    conn: Connection, user_id: UUID, title: str, company: str, source_url: str | None
) -> UUID | None:
    """Return the earliest of the user's jobs that looks like the same listing."""
    url_key = normalize_url(source_url)
    title_key = normalize_text(title)
    company_key = normalize_company(company)
    rows = conn.execute(
        text("SELECT id, title, company, source_url FROM jobpilot.jobs "
             "WHERE user_id = :u ORDER BY created_at, id"),
        {"u": user_id},
    )
    for row in rows:
        if url_key and normalize_url(row.source_url) == url_key:
            return row.id
        if normalize_company(row.company) == company_key and normalize_text(row.title) == title_key:
            return row.id
    return None


def create_job(conn: Connection, user_id: UUID, data: dict) -> dict:
    """Store a manually entered job, flagging (never merging) likely duplicates."""
    duplicate_of = find_likely_duplicate(
        conn, user_id, data["title"], data["company"], data["source_url"]
    )
    row = conn.execute(
        text(
            "INSERT INTO jobpilot.jobs (user_id, title, company, location, work_mode, "
            "salary_min, salary_max, salary_currency, salary_period, description, "
            "source_url, source_name, duplicate_of_job_id) "
            "VALUES (:user_id, :title, :company, :location, :work_mode, :salary_min, "
            ":salary_max, :salary_currency, :salary_period, :description, :source_url, "
            f":source_name, :duplicate_of_job_id) RETURNING {DETAIL_COLUMNS}"
        ),
        {**data, "user_id": user_id, "duplicate_of_job_id": duplicate_of},
    ).mappings().one()
    return dict(row)


def list_jobs(conn: Connection, user_id: UUID, decision: str | None = None) -> list[dict]:
    sql = (
        f"SELECT {LIST_COLUMNS}, a.eligibility, a.fit, a.fit_score FROM jobpilot.jobs j "
        "LEFT JOIN jobpilot.job_assessments a ON a.user_id = j.user_id AND a.job_id = j.id "
        "WHERE j.user_id = :u"
    )
    params: dict = {"u": user_id}
    if decision:
        sql += " AND j.decision = :d"
        params["d"] = decision
    sql += " ORDER BY COALESCE(j.posted_at, j.created_at) DESC, j.id LIMIT 500"
    return [dict(r) for r in conn.execute(text(sql), params).mappings()]


def get_job(conn: Connection, user_id: UUID, job_id: UUID) -> dict | None:
    row = conn.execute(
        text(f"SELECT {DETAIL_COLUMNS} FROM jobpilot.jobs WHERE user_id = :u AND id = :id"),
        {"u": user_id, "id": job_id},
    ).mappings().one_or_none()
    return dict(row) if row else None


def set_decision(
    conn: Connection, user_id: UUID, job_id: UUID, decision: str, reason: str | None
) -> dict | None:
    row = conn.execute(
        text(
            "UPDATE jobpilot.jobs SET decision = :d, rejection_reason = :r "
            f"WHERE user_id = :u AND id = :id RETURNING {DETAIL_COLUMNS}"
        ),
        {"d": decision, "r": reason, "u": user_id, "id": job_id},
    ).mappings().one_or_none()
    return dict(row) if row else None


def clear_duplicate_flag(conn: Connection, user_id: UUID, job_id: UUID) -> dict | None:
    row = conn.execute(
        text(
            "UPDATE jobpilot.jobs SET duplicate_of_job_id = NULL "
            f"WHERE user_id = :u AND id = :id RETURNING {DETAIL_COLUMNS}"
        ),
        {"u": user_id, "id": job_id},
    ).mappings().one_or_none()
    return dict(row) if row else None


def delete_job(
    conn: Connection, user_id: UUID, job_id: UUID
) -> Literal["deleted", "not_found", "has_applications"]:
    params = {"u": user_id, "id": job_id}
    has_applications = conn.execute(
        text("SELECT EXISTS (SELECT 1 FROM jobpilot.applications "
             "WHERE user_id = :u AND job_id = :id)"),
        params,
    ).scalar_one()
    if has_applications:
        return "has_applications"
    deleted = conn.execute(
        text("DELETE FROM jobpilot.jobs WHERE user_id = :u AND id = :id RETURNING id"),
        params,
    ).scalar_one_or_none()
    return "deleted" if deleted else "not_found"


def clear_unreviewed(conn: Connection, user_id: UUID) -> int:
    """Delete discovered jobs the user hasn't acted on.

    Keeps saved and passed jobs, jobs the user added, and any job with an application.
    """
    return conn.execute(
        text(
            "DELETE FROM jobpilot.jobs j WHERE j.user_id = :u AND j.decision = 'undecided' "
            "AND j.source_kind <> 'manual' AND NOT EXISTS ("
            "SELECT 1 FROM jobpilot.applications a WHERE a.user_id = j.user_id AND a.job_id = j.id)"
        ),
        {"u": user_id},
    ).rowcount
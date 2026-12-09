"""Applications: started from jobs, tracked through statuses, with an append-only history."""

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import Connection, text

STATUSES = ("preparing", "applied", "assessment", "interview", "offer", "rejected", "withdrawn")
ACTIVE = ("preparing", "applied", "assessment", "interview", "offer")
FOLLOW_UP_STATUSES = ("applied", "assessment", "interview")
ENDS_FOLLOW_UPS = ("offer", "rejected", "withdrawn")
FOLLOW_UP_DAYS = 7

APP_COLUMNS = (
    "a.id, a.job_id, a.status, a.applied_on, a.notes, a.next_follow_up_on, a.created_at, "
    "a.updated_at, j.title AS job_title, j.company AS job_company, "
    "j.location AS job_location, j.source_url AS job_url"
)
_FROM = (
    "FROM jobpilot.applications a "
    "JOIN jobpilot.jobs j ON j.user_id = a.user_id AND j.id = a.job_id"
)


class JobNotFound(Exception):
    """The job doesn't exist for this user."""


def today_for(conn: Connection, user_id: UUID) -> date:
    """Today's date in the user's own timezone."""
    return conn.execute(
        text("SELECT (now() AT TIME ZONE timezone)::date FROM jobpilot.profiles WHERE user_id = :u"),
        {"u": user_id},
    ).scalar_one()


def _record(conn: Connection, user_id: UUID, application_id: UUID, event_type: str,
            from_status: str | None, to_status: str | None) -> None:
    conn.execute(
        text(
            "INSERT INTO jobpilot.application_events "
            "(user_id, application_id, event_type, from_status, to_status, actor, occurred_at) "
            "VALUES (:u, :a, :t, :f, :to, 'user', clock_timestamp())"
        ),
        {"u": user_id, "a": application_id, "t": event_type, "f": from_status, "to": to_status},
    )


def active_application_for_job(conn: Connection, user_id: UUID, job_id: UUID) -> UUID | None:
    return conn.execute(
        text(
            "SELECT id FROM jobpilot.applications WHERE user_id = :u AND job_id = :j "
            "AND status IN ('preparing', 'applied', 'assessment', 'interview', 'offer') "
            "ORDER BY created_at DESC, id LIMIT 1"
        ),
        {"u": user_id, "j": job_id},
    ).scalar_one_or_none()


def get_application(conn: Connection, user_id: UUID, application_id: UUID) -> dict | None:
    row = conn.execute(
        text(f"SELECT {APP_COLUMNS} {_FROM} WHERE a.user_id = :u AND a.id = :a"),
        {"u": user_id, "a": application_id},
    ).mappings().one_or_none()
    if row is None:
        return None
    events = conn.execute(
        text(
            "SELECT event_type, from_status, to_status, actor, occurred_at "
            "FROM jobpilot.application_events WHERE user_id = :u AND application_id = :a "
            "ORDER BY occurred_at, id"
        ),
        {"u": user_id, "a": application_id},
    ).mappings().all()
    return {**dict(row), "events": [dict(e) for e in events]}


def start_application(conn: Connection, user_id: UUID, job_id: UUID) -> tuple[dict, bool]:
    """Start an application for a job, or return the active one. Saves the job too."""
    exists = conn.execute(
        text("SELECT EXISTS (SELECT 1 FROM jobpilot.jobs WHERE user_id = :u AND id = :j)"),
        {"u": user_id, "j": job_id},
    ).scalar_one()
    if not exists:
        raise JobNotFound()
    existing = active_application_for_job(conn, user_id, job_id)
    if existing is not None:
        return get_application(conn, user_id, existing), False

    application_id = conn.execute(
        text("INSERT INTO jobpilot.applications (user_id, job_id, status) "
             "VALUES (:u, :j, 'preparing') RETURNING id"),
        {"u": user_id, "j": job_id},
    ).scalar_one()
    _record(conn, user_id, application_id, "created", None, "preparing")
    conn.execute(
        text("UPDATE jobpilot.jobs SET decision = 'saved', rejection_reason = NULL "
             "WHERE user_id = :u AND id = :j AND decision <> 'saved'"),
        {"u": user_id, "j": job_id},
    )
    return get_application(conn, user_id, application_id), True


def list_applications(conn: Connection, user_id: UUID) -> list[dict]:
    rows = conn.execute(
        text(f"SELECT {APP_COLUMNS} {_FROM} WHERE a.user_id = :u ORDER BY a.updated_at DESC, a.id"),
        {"u": user_id},
    ).mappings()
    return [dict(r) for r in rows]


def follow_ups_due(conn: Connection, user_id: UUID) -> list[dict]:
    rows = conn.execute(
        text(
            f"SELECT {APP_COLUMNS} {_FROM} WHERE a.user_id = :u "
            "AND a.next_follow_up_on IS NOT NULL AND a.next_follow_up_on <= :today "
            "AND a.status IN ('applied', 'assessment', 'interview') "
            "ORDER BY a.next_follow_up_on, a.id"
        ),
        {"u": user_id, "today": today_for(conn, user_id)},
    ).mappings()
    return [dict(r) for r in rows]


def update_application(conn: Connection, user_id: UUID, application_id: UUID,
                       changes: dict) -> dict | None:
    current = conn.execute(
        text("SELECT status, applied_on, next_follow_up_on FROM jobpilot.applications "
             "WHERE user_id = :u AND id = :a"),
        {"u": user_id, "a": application_id},
    ).mappings().one_or_none()
    if current is None:
        return None

    updates = {k: changes[k] for k in ("notes", "applied_on", "next_follow_up_on") if k in changes}
    new_status = changes.get("status")
    status_changed = bool(new_status) and new_status != current["status"]
    if status_changed:
        updates["status"] = new_status
        if new_status == "applied":
            applied_on = updates.get("applied_on") or current["applied_on"] or today_for(conn, user_id)
            updates["applied_on"] = applied_on
            if not (updates.get("next_follow_up_on") or current["next_follow_up_on"]):
                updates["next_follow_up_on"] = applied_on + timedelta(days=FOLLOW_UP_DAYS)
        elif new_status in ENDS_FOLLOW_UPS:
            updates["next_follow_up_on"] = None

    if updates:
        assignments = ", ".join(f"{key} = :{key}" for key in updates)
        conn.execute(
            text(f"UPDATE jobpilot.applications SET {assignments} WHERE user_id = :u AND id = :a"),
            {**updates, "u": user_id, "a": application_id},
        )
    if status_changed:
        _record(conn, user_id, application_id, "status_changed", current["status"], new_status)
    return get_application(conn, user_id, application_id)
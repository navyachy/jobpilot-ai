"""Read-only summary of a user's job search for the dashboard."""

from uuid import UUID

from sqlalchemy import Connection, text

JOB_DECISIONS = ("undecided", "saved", "rejected")
APPLICATION_STATUSES = (
    "preparing", "applied", "assessment", "interview", "offer", "rejected", "withdrawn",
)


def load_summary(conn: Connection, user_id: UUID) -> dict[str, dict[str, int]]:
    """Count the user's jobs by decision and applications by status."""
    jobs = dict.fromkeys(JOB_DECISIONS, 0)
    for decision, count in conn.execute(
        text("SELECT decision, count(*) FROM jobpilot.jobs "
             "WHERE user_id = :u GROUP BY decision"),
        {"u": user_id},
    ):
        jobs[decision] = count

    applications = dict.fromkeys(APPLICATION_STATUSES, 0)
    for status, count in conn.execute(
        text("SELECT status, count(*) FROM jobpilot.applications "
             "WHERE user_id = :u GROUP BY status"),
        {"u": user_id},
    ):
        applications[status] = count

    return {"jobs": jobs, "applications": applications}
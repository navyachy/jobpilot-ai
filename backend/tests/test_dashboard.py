"""The dashboard summary counts only the signed-in user's data."""

from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import get_engine, set_identity
from app.modules.accounts import initialize_user
from app.modules.dashboard import load_summary

pytestmark = pytest.mark.skipif(
    not get_settings().database_configured,
    reason="Database settings missing in backend/.env",
)


def test_summary_counts_only_this_users_data():
    a, b = uuid4(), uuid4()
    with get_engine().connect() as conn:
        trans = conn.begin()
        try:
            for uid in (a, b):
                set_identity(conn, uid)
                initialize_user(conn, uid)
                conn.execute(text(
                    "INSERT INTO jobpilot.jobs (user_id, title, company, description, decision) "
                    "VALUES (:u, 'Analyst', 'Acme', 'Test', 'saved')"), {"u": uid})
            set_identity(conn, a)
            job = conn.execute(text(
                "INSERT INTO jobpilot.jobs (user_id, title, company, description) "
                "VALUES (:u, 'Engineer', 'Beta', 'Test') RETURNING id"), {"u": a}).scalar_one()
            conn.execute(text(
                "INSERT INTO jobpilot.applications (user_id, job_id, status) "
                "VALUES (:u, :j, 'interview')"), {"u": a, "j": job})
            summary = load_summary(conn, a)
        finally:
            trans.rollback()

    assert summary["jobs"] == {"undecided": 1, "saved": 1, "rejected": 0}
    assert summary["applications"]["interview"] == 1
    assert sum(summary["applications"].values()) == 1
"""Account initialisation and account-state checks."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Connection, text

from app.db.session import user_transaction


def require_active_account(conn: Connection, user_id: UUID) -> None:
    """Reject the request unless the account exists and is active."""
    state = conn.execute(
        text("SELECT account_state FROM jobpilot.app_users WHERE user_id = :u"),
        {"u": user_id},
    ).scalar_one_or_none()
    if state is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Account not initialised")
    if state != "active":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Account is not active")


def initialize_user(conn: Connection, user_id: UUID) -> None:
    """Idempotently create the user's app records. Never overwrites data.

    The account row is created first and its state checked before any
    other records, so an account pending deletion is never re-populated.
    """
    params = {"u": user_id}
    conn.execute(
        text("INSERT INTO jobpilot.app_users (user_id) VALUES (:u) "
             "ON CONFLICT (user_id) DO NOTHING"),
        params,
    )
    require_active_account(conn, user_id)
    conn.execute(
        text("INSERT INTO jobpilot.profiles (user_id) VALUES (:u) "
             "ON CONFLICT (user_id) DO NOTHING"),
        params,
    )
    conn.execute(
        text("INSERT INTO jobpilot.job_preferences (user_id) VALUES (:u) "
             "ON CONFLICT (user_id) DO NOTHING"),
        params,
    )


@contextmanager
def active_user_transaction(user_id: UUID) -> Iterator[Connection]:
    """User-scoped transaction that first confirms the account is active."""
    with user_transaction(user_id) as conn:
        require_active_account(conn, user_id)
        yield conn
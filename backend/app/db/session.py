"""Database access for user-owned data.

Every transaction that touches user data must go through user_transaction(),
which sets the verified user's ID transaction-locally (decision U-09).
RLS policies read it via jobpilot.current_user_id() and return nothing when
it is missing, so a forgotten identity fails closed.
"""

import ssl
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from uuid import UUID

from sqlalchemy import Connection, Engine, create_engine, text
from sqlalchemy.engine import URL

from app.core.config import get_settings

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _ssl_context(root_cert: str | None) -> ssl.SSLContext:
    """TLS that verifies the server certificate and hostname."""
    context = ssl.create_default_context()
    if root_cert:
        cert_path = Path(root_cert)
        if not cert_path.is_absolute():
            cert_path = BACKEND_DIR / cert_path
        context.load_verify_locations(cafile=str(cert_path))
    return context


@lru_cache
def get_engine() -> Engine:
    """Create the shared connection pool for the restricted jobpilot_app role."""
    settings = get_settings()
    if not settings.database_configured:
        raise RuntimeError("Database settings are missing; see backend/.env.example")

    url = URL.create(
        drivername="postgresql+pg8000",
        username=settings.db_user,
        password=settings.jobpilot_app_db_password.get_secret_value(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )
    return create_engine(
        url,
        pool_size=5,
        max_overflow=5,
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args={
            "ssl_context": _ssl_context(settings.db_ssl_root_cert),
            "timeout": 30,
            "application_name": "jobpilot-api",
        },
    )


def set_identity(conn: Connection, user_id: UUID) -> None:
    """Set the verified user ID for the current transaction only."""
    if not isinstance(user_id, UUID):
        raise TypeError("user_id must be a verified UUID")
    conn.execute(
        text("SELECT set_config('app.user_id', CAST(:uid AS text), true)"),
        {"uid": str(user_id)},
    )


@contextmanager
def user_transaction(user_id: UUID) -> Iterator[Connection]:
    """Open a short transaction scoped to one verified user.

    Commits on success, rolls back on error. The identity disappears when
    the transaction ends, so it cannot leak to the next pooled request.
    """
    with get_engine().begin() as conn:
        set_identity(conn, user_id)
        yield conn
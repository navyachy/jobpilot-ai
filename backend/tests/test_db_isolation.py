"""Database isolation tests for the restricted runtime role.

Each test runs inside a transaction that is always rolled back,
so no test data is left behind in the database.
"""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.config import get_settings
from app.db.session import get_engine, set_identity, user_transaction

pytestmark = pytest.mark.skipif(
    not get_settings().database_configured,
    reason="Database settings missing in backend/.env",
)

TABLES = ["app_users", "profiles", "job_preferences", "jobs", "applications", "application_events"]
PERMISSION_DENIED = "42501"
FOREIGN_KEY_VIOLATION = "23503"


@pytest.fixture
def conn():
    with get_engine().connect() as c:
        trans = c.begin()
        try:
            yield c
        finally:
            trans.rollback()


def clear_identity(conn):
    conn.execute(text("SELECT set_config('app.user_id', CAST('' AS text), true)"))


def sqlstate_of(err: DBAPIError) -> str | None:
    """Extract the PostgreSQL error code from a pg8000 error."""
    orig = err.orig
    code = getattr(orig, "sqlstate", None)
    if code is None and orig.args and isinstance(orig.args[0], dict):
        code = orig.args[0].get("C")
    return code


def expect_error(conn, sqlstate, sql, params=None):
    with pytest.raises(DBAPIError) as exc:
        with conn.begin_nested():
            conn.execute(text(sql), params or {})
    assert sqlstate_of(exc.value) == sqlstate, str(exc.value)


def seed_user(conn, uid: UUID) -> dict:
    """Create one row in every table for this user."""
    set_identity(conn, uid)
    p = {"u": uid}
    conn.execute(text("INSERT INTO jobpilot.app_users (user_id) VALUES (:u)"), p)
    conn.execute(text("INSERT INTO jobpilot.profiles (user_id) VALUES (:u)"), p)
    conn.execute(text("INSERT INTO jobpilot.job_preferences (user_id) VALUES (:u)"), p)
    job = conn.execute(text(
        "INSERT INTO jobpilot.jobs (user_id, title, company, description) "
        "VALUES (:u, 'Data Analyst', 'Acme', 'Test job') RETURNING id"), p).scalar_one()
    app = conn.execute(text(
        "INSERT INTO jobpilot.applications (user_id, job_id) VALUES (:u, :j) RETURNING id"),
        {"u": uid, "j": job}).scalar_one()
    conn.execute(text(
        "INSERT INTO jobpilot.application_events (user_id, application_id, event_type) "
        "VALUES (:u, :a, 'created')"), {"u": uid, "a": app})
    return {"job": job, "app": app}


def test_runtime_role_is_restricted(conn):
    row = conn.execute(text(
        "SELECT current_user, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb "
        "FROM pg_roles WHERE rolname = current_user")).one()
    assert row[0] == "jobpilot_app"
    assert not any(row[1:])
    owned = conn.execute(text(
        "SELECT count(*) FROM pg_class WHERE relowner = "
        "(SELECT oid FROM pg_roles WHERE rolname = current_user)")).scalar_one()
    assert owned == 0
    assert conn.execute(text("SHOW statement_timeout")).scalar_one() == "15s"
    expect_error(conn, PERMISSION_DENIED, "CREATE TABLE jobpilot.should_fail (id int)")


def test_api_roles_have_no_access(conn):
    for role in ["anon", "authenticated", "service_role"]:
        assert not conn.execute(text(
            "SELECT has_schema_privilege(CAST(:r AS name), 'jobpilot', 'USAGE')"),
            {"r": role}).scalar_one()
        for table in TABLES:
            for priv in ["SELECT", "INSERT", "UPDATE", "DELETE"]:
                assert not conn.execute(text(
                    "SELECT has_table_privilege(CAST(:r AS name), CAST(:t AS text), "
                    "CAST(:p AS text))"),
                    {"r": role, "t": f"jobpilot.{table}", "p": priv}).scalar_one()


def test_no_identity_sees_and_writes_nothing(conn):
    seed_user(conn, uuid4())
    clear_identity(conn)
    for table in TABLES:
        assert conn.execute(text(f"SELECT count(*) FROM jobpilot.{table}")).scalar_one() == 0
    expect_error(conn, PERMISSION_DENIED,
                 "INSERT INTO jobpilot.app_users (user_id) VALUES (:u)", {"u": uuid4()})


def test_other_users_rows_are_invisible(conn):
    a, b = uuid4(), uuid4()
    seed_user(conn, a)
    seed_user(conn, b)
    set_identity(conn, b)
    for table in TABLES:
        owners = conn.execute(text(f"SELECT user_id FROM jobpilot.{table}")).scalars().all()
        assert owners and all(owner == b for owner in owners), table


def test_cannot_insert_rows_for_another_user(conn):
    a, b = uuid4(), uuid4()
    seed_user(conn, a)
    seed_user(conn, b)
    set_identity(conn, b)
    expect_error(conn, PERMISSION_DENIED,
                 "INSERT INTO jobpilot.jobs (user_id, title, company, description) "
                 "VALUES (:a, 'x', 'y', 'z')", {"a": a})


def test_cannot_update_or_delete_other_users_rows(conn):
    a, b = uuid4(), uuid4()
    a_rows = seed_user(conn, a)
    seed_user(conn, b)
    set_identity(conn, b)
    for table, row_id in [("jobs", a_rows["job"]), ("applications", a_rows["app"])]:
        r = conn.execute(text(f"UPDATE jobpilot.{table} SET updated_at = now() WHERE id = :i"),
                         {"i": row_id})
        assert r.rowcount == 0
    assert conn.execute(text("DELETE FROM jobpilot.applications WHERE id = :i"),
                        {"i": a_rows["app"]}).rowcount == 0
    assert conn.execute(text("DELETE FROM jobpilot.jobs WHERE id = :i"),
                        {"i": a_rows["job"]}).rowcount == 0
    set_identity(conn, a)
    assert conn.execute(text("SELECT title FROM jobpilot.jobs WHERE id = :i"),
                        {"i": a_rows["job"]}).scalar_one() == "Data Analyst"


def test_cannot_move_a_row_to_another_user(conn):
    a, b = uuid4(), uuid4()
    a_rows = seed_user(conn, a)
    seed_user(conn, b)
    set_identity(conn, a)
    expect_error(conn, PERMISSION_DENIED,
                 "UPDATE jobpilot.jobs SET user_id = :b WHERE id = :j",
                 {"b": b, "j": a_rows["job"]})


def test_cannot_reference_another_users_rows(conn):
    a, b = uuid4(), uuid4()
    a_rows = seed_user(conn, a)
    b_rows = seed_user(conn, b)
    set_identity(conn, b)
    expect_error(conn, FOREIGN_KEY_VIOLATION,
                 "INSERT INTO jobpilot.applications (user_id, job_id) VALUES (:b, :j)",
                 {"b": b, "j": a_rows["job"]})
    expect_error(conn, FOREIGN_KEY_VIOLATION,
                 "INSERT INTO jobpilot.application_events (user_id, application_id, event_type) "
                 "VALUES (:b, :a, 'created')", {"b": b, "a": a_rows["app"]})
    expect_error(conn, FOREIGN_KEY_VIOLATION,
                 "UPDATE jobpilot.jobs SET duplicate_of_job_id = :aj WHERE id = :bj",
                 {"aj": a_rows["job"], "bj": b_rows["job"]})


def test_app_cannot_change_account_state(conn):
    a = uuid4()
    seed_user(conn, a)
    expect_error(conn, PERMISSION_DENIED,
                 "UPDATE jobpilot.app_users SET account_state = 'active'")
    new_user = uuid4()
    set_identity(conn, new_user)
    expect_error(conn, PERMISSION_DENIED,
                 "INSERT INTO jobpilot.app_users (user_id, account_state) VALUES (:u, 'active')",
                 {"u": new_user})


def test_history_is_append_only(conn):
    seed_user(conn, uuid4())
    expect_error(conn, PERMISSION_DENIED,
                 "UPDATE jobpilot.application_events SET to_status = 'offer'")
    expect_error(conn, PERMISSION_DENIED, "DELETE FROM jobpilot.application_events")


def test_identity_is_cleared_after_each_transaction():
    uid = uuid4()
    current = text("SELECT jobpilot.current_user_id()")
    with get_engine().connect() as c:
        with c.begin():
            set_identity(c, uid)
            assert c.execute(current).scalar_one() == uid
        with c.begin():
            assert c.execute(current).scalar_one() is None
    with user_transaction(uid) as c:
        assert c.execute(current).scalar_one() == uid
    with get_engine().connect() as c:
        assert c.execute(current).scalar_one() is None
"""Tests for access-token verification and the /api/me endpoints.

Tokens are signed with a locally generated test key; the JWKS client is
replaced so no network call is made. Database tests roll back.
"""

import time
from contextlib import contextmanager
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.routes import me as me_routes
from app.core import auth
from app.core.config import get_settings
from app.db.session import get_engine, set_identity
from app.main import app
from app.modules.accounts import initialize_user

settings = get_settings()
pytestmark = pytest.mark.skipif(
    not settings.supabase_jwt_issuer,
    reason="SUPABASE_JWT_ISSUER missing in backend/.env",
)
db_required = pytest.mark.skipif(
    not settings.database_configured,
    reason="Database settings missing in backend/.env",
)

TEST_KEY = ec.generate_private_key(ec.SECP256R1())
OTHER_KEY = ec.generate_private_key(ec.SECP256R1())


class FakeSigningKey:
    def __init__(self, key):
        self.key = key


class FakeJWKSClient:
    def get_signing_key_from_jwt(self, token):
        return FakeSigningKey(TEST_KEY.public_key())


@pytest.fixture(autouse=True)
def fake_jwks(monkeypatch):
    monkeypatch.setattr(auth, "get_jwks_client", lambda: FakeJWKSClient())


def make_token(sub=None, key=TEST_KEY, alg="ES256", **overrides):
    now = int(time.time())
    claims = {
        "sub": str(sub or uuid4()),
        "aud": settings.supabase_jwt_audience,
        "iss": settings.supabase_jwt_issuer,
        "role": "authenticated",
        "iat": now,
        "exp": now + 3600,
        "is_anonymous": False,
    }
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, key, algorithm=alg)


@contextmanager
def rollback_only_transaction(user_id):
    with get_engine().connect() as conn:
        trans = conn.begin()
        try:
            set_identity(conn, user_id)
            yield conn
        finally:
            trans.rollback()


def test_valid_token_returns_user_id():
    uid = uuid4()
    assert auth.verify_access_token(make_token(sub=uid)) == uid


@pytest.mark.parametrize("overrides", [
    {"exp": int(time.time()) - 3600},
    {"aud": "anon"},
    {"iss": "https://evil.example.com/auth/v1"},
    {"role": "anon"},
    {"role": "service_role"},
    {"is_anonymous": True},
    {"sub": "not-a-uuid"},
    {"exp": None},
])
def test_invalid_claims_are_rejected(overrides):
    with pytest.raises(auth.AuthError):
        auth.verify_access_token(make_token(**overrides))


def test_token_signed_with_wrong_key_is_rejected():
    with pytest.raises(auth.AuthError):
        auth.verify_access_token(make_token(key=OTHER_KEY))


def test_hs256_token_is_rejected():
    # Algorithm-confusion attempt: an HMAC-signed token must never be accepted.
    token = make_token(key="attacker-chosen-secret-that-is-long-enough", alg="HS256")
    with pytest.raises(auth.AuthError):
        auth.verify_access_token(token)


def test_tampered_token_is_rejected():
    header, _, signature = make_token().split(".")
    forged_payload = make_token(sub=uuid4()).split(".")[1]
    with pytest.raises(auth.AuthError):
        auth.verify_access_token(f"{header}.{forged_payload}.{signature}")


def test_me_requires_a_valid_token():
    client = TestClient(app)
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


@db_required
def test_initialize_user_is_idempotent():
    uid = uuid4()
    with rollback_only_transaction(uid) as conn:
        initialize_user(conn, uid)
        initialize_user(conn, uid)
        for table in ["app_users", "profiles", "job_preferences"]:
            count = conn.execute(text(f"SELECT count(*) FROM jobpilot.{table}")).scalar_one()
            assert count == 1, table


@db_required
def test_me_endpoints(monkeypatch):
    monkeypatch.setattr(me_routes, "user_transaction", rollback_only_transaction)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {make_token()}"}
    assert client.get("/api/me", headers=headers).status_code == 403  # not initialised
    response = client.post("/api/me/initialize", headers=headers)
    assert response.status_code == 200
    assert response.json()["account_state"] == "active"

def test_beta_allowlist_blocks_uninvited_emails(monkeypatch):
    from fastapi import HTTPException
    from fastapi.security import HTTPAuthorizationCredentials

    monkeypatch.setattr(settings, "beta_allowed_emails", "Tester@Example.com, other@example.com")

    def creds(token):
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    assert auth.get_current_user_id(creds(make_token(email=" tester@example.com")))
    for token in (make_token(email="stranger@example.com"), make_token()):
        with pytest.raises(HTTPException) as exc:
            auth.get_current_user_id(creds(token))
        assert exc.value.status_code == 403
        assert "private beta" in exc.value.detail
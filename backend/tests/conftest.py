"""Shared test fixtures.

`api` is a test client whose database work all runs inside one transaction
that is rolled back after each test, so tests leave nothing behind.
The mock AI is always used, so tests never call a real AI service.
"""

import time
from contextlib import contextmanager
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.ai.provider import MockProvider
from app.api.routes import me as me_routes
from app.api.routes import resumes as resume_routes
from app.core import auth
from app.core.config import get_settings
from app.db.session import get_engine, set_identity
from app.main import app
from app.modules import accounts

_API_TEST_KEY = ec.generate_private_key(ec.SECP256R1())


class _FakeSigningKey:
    def __init__(self, key):
        self.key = key


class _FakeJWKSClient:
    def get_signing_key_from_jwt(self, token):
        return _FakeSigningKey(_API_TEST_KEY.public_key())


def _headers_for_new_identity() -> dict[str, str]:
    settings = get_settings()
    now = int(time.time())
    token = jwt.encode(
        {
            "sub": str(uuid4()),
            "aud": settings.supabase_jwt_audience,
            "iss": settings.supabase_jwt_issuer,
            "role": "authenticated",
            "iat": now,
            "exp": now + 3600,
        },
        _API_TEST_KEY,
        algorithm="ES256",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api(monkeypatch):
    settings = get_settings()
    if not (settings.database_configured and settings.supabase_jwt_issuer):
        pytest.skip("Database or auth settings missing in backend/.env")
    monkeypatch.setattr(auth, "get_jwks_client", lambda: _FakeJWKSClient())
    monkeypatch.setattr(resume_routes, "get_ai_provider", lambda: MockProvider())

    with get_engine().connect() as conn:
        outer = conn.begin()

        @contextmanager
        def shared_transaction(user_id):
            with conn.begin_nested():
                set_identity(conn, user_id)
                yield conn

        monkeypatch.setattr(accounts, "user_transaction", shared_transaction)
        monkeypatch.setattr(me_routes, "user_transaction", shared_transaction)
        try:
            yield TestClient(app)
        finally:
            outer.rollback()


@pytest.fixture
def make_headers(api):
    """Headers for a signed-in user whose account is NOT yet initialised."""
    return _headers_for_new_identity


@pytest.fixture
def new_user(api):
    """Create a signed-in, initialised user and return their request headers."""

    def _create() -> dict[str, str]:
        headers = _headers_for_new_identity()
        response = api.post("/api/me/initialize", headers=headers)
        assert response.status_code == 200, response.text
        return headers

    return _create
"""Supabase access-token verification (decision A-19) and the private beta allowlist.

Tokens are verified with the project's public ES256 keys from JWKS.
No signing secret is stored in the backend.
"""

from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import PyJWKClientConnectionError

from app.core.config import get_settings

ALLOWED_ALGORITHMS = ["ES256"]
REQUIRED_CLAIMS = ["exp", "iat", "sub", "aud", "iss", "role"]
BETA_MESSAGE = "JobPilot is in private beta. Ask the JobPilot team to add your email address."

_bearer = HTTPBearer(auto_error=False)


class AuthError(Exception):
    """The access token is missing or invalid."""


@lru_cache
def get_jwks_client() -> jwt.PyJWKClient:
    """Client that fetches and caches the project's public signing keys."""
    settings = get_settings()
    if not settings.supabase_url:
        raise RuntimeError("SUPABASE_URL is not configured")
    jwks_url = settings.supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json"
    return jwt.PyJWKClient(jwks_url, cache_jwk_set=True, lifespan=600, timeout=10)


def verify_claims(token: str) -> dict:
    """Verify a Supabase access token and return its claims."""
    settings = get_settings()
    if not settings.supabase_jwt_issuer:
        raise RuntimeError("SUPABASE_JWT_ISSUER is not configured")
    try:
        signing_key = get_jwks_client().get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=ALLOWED_ALGORITHMS,
            audience=settings.supabase_jwt_audience,
            issuer=settings.supabase_jwt_issuer,
            options={"require": REQUIRED_CLAIMS},
            leeway=30,
        )
    except PyJWKClientConnectionError:
        raise
    except jwt.PyJWTError as exc:
        raise AuthError("invalid token") from exc

    if claims.get("role") != "authenticated" or claims.get("is_anonymous") is True:
        raise AuthError("not an authenticated user")
    try:
        UUID(str(claims["sub"]))
    except ValueError as exc:
        raise AuthError("invalid subject") from exc
    return claims


def verify_access_token(token: str) -> UUID:
    """Verify a Supabase access token and return the user's ID."""
    return UUID(str(verify_claims(token)["sub"]))


def _allowed_emails() -> set[str]:
    raw = get_settings().beta_allowed_emails or ""
    return {email.strip().lower() for email in raw.split(",") if email.strip()}


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> UUID:
    """FastAPI dependency: the verified user ID, 401 if not signed in, 403 if not invited."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    try:
        claims = verify_claims(credentials.credentials)
    except AuthError:
        raise unauthorized from None
    except PyJWKClientConnectionError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service unavailable",
        ) from None

    allowed = _allowed_emails()
    if allowed and str(claims.get("email") or "").strip().lower() not in allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=BETA_MESSAGE)
    return UUID(str(claims["sub"]))
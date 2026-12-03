"""Health check route."""

from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Return basic service health status."""
    settings = get_settings()
    return {
        "status": "ok",
        "service": "jobpilot-ai-backend",
        "environment": settings.app_env,
    }

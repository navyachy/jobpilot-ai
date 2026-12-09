"""Which job sources are configured."""

from functools import lru_cache

from app.core.config import get_settings
from app.sources.adzuna import AdzunaClient
from app.sources.base import JobSource


@lru_cache
def get_job_sources() -> list[JobSource]:
    settings = get_settings()
    sources: list[JobSource] = []
    if settings.adzuna_app_id and settings.adzuna_app_key:
        sources.append(
            AdzunaClient(
                settings.adzuna_app_id,
                settings.adzuna_app_key.get_secret_value(),
                settings.adzuna_country,
            )
        )
    return sources
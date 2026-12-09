"""Shared types for job sources."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


class SourceUnavailable(Exception):
    """A job source could not be reached or gave an unusable answer."""


@dataclass(frozen=True)
class FoundJob:
    source_kind: str
    external_id: str
    title: str
    company: str
    location: str | None
    description: str
    description_is_partial: bool
    source_url: str | None
    source_name: str
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    salary_period: str | None
    posted_at: datetime | None
    work_mode: str | None = None


class JobSource(Protocol):
    kind: str

    def search(self, what: str, where: str | None) -> list[FoundJob]: ...
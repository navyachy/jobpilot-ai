"""Adzuna job search (licensed API, decision A-12)."""

import html
import re
from datetime import datetime

import httpx

from app.modules.titles import expand_query
from app.sources.base import FoundJob, SourceUnavailable

_TAGS = re.compile(r"<[^>]+>")
_SPACES = re.compile(r"\s+")
_SAFE_URL = re.compile(r"^https?://\S+$", re.IGNORECASE)
CURRENCIES = {"in": "INR", "gb": "GBP", "us": "USD", "sg": "SGD", "au": "AUD", "ca": "CAD"}
BROAD_DAYS = 30


def _clean(value, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    return _SPACES.sub(" ", html.unescape(_TAGS.sub("", value))).strip()[:limit]


def _display_name(value) -> str | None:
    return value.get("display_name") if isinstance(value, dict) else None


def _parse_date(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _money(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and value >= 0 else None


class AdzunaClient:
    """Searches Adzuna for recent jobs, newest first."""

    kind = "adzuna"

    def __init__(
        self,
        app_id: str,
        app_key: str,
        country: str = "in",
        *,
        client: httpx.Client | None = None,
        max_days_old: int = 14,
        results_per_page: int = 50,
    ):
        self._app_id = app_id
        self._app_key = app_key
        self._country = country
        self._currency = CURRENCIES.get(country)
        self._client = client or httpx.Client(timeout=20)
        self._max_days_old = max_days_old
        self._results_per_page = results_per_page

    def search(self, what: str, where: str | None) -> list[FoundJob]:
        """Precise search: the words must be in the job title."""
        return self._search({"title_only": what}, where, self._max_days_old)

    def search_broad(self, what: str, where: str | None) -> list[FoundJob]:
        """Broader search (keywords anywhere, last 30 days), used when results are thin."""
        return self._search({"what": expand_query(what)}, where, BROAD_DAYS)

    def _search(self, query: dict, where: str | None, days: int) -> list[FoundJob]:
        params = {
            "app_id": self._app_id,
            "app_key": self._app_key,
            **query,
            "results_per_page": self._results_per_page,
            "max_days_old": days,
            "sort_by": "date",
            "content-type": "application/json",
        }
        if where:
            params["where"] = where
        try:
            response = self._client.get(
                f"https://api.adzuna.com/v1/api/jobs/{self._country}/search/1", params=params
            )
        except httpx.HTTPError as exc:
            raise SourceUnavailable(f"Adzuna: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise SourceUnavailable(f"Adzuna: HTTP {response.status_code}")
        try:
            results = response.json().get("results", [])
        except (ValueError, AttributeError) as exc:
            raise SourceUnavailable("Adzuna: unreadable response") from exc

        jobs = []
        for raw in results if isinstance(results, list) else []:
            job = self._to_job(raw)
            if job is not None:
                jobs.append(job)
        return jobs

    def _to_job(self, raw) -> FoundJob | None:
        if not isinstance(raw, dict):
            return None
        external_id = str(raw.get("id") or "").strip()[:200]
        title = _clean(raw.get("title"), 300)
        if not external_id or not title:
            return None

        url = raw.get("redirect_url")
        source_url = url if isinstance(url, str) and len(url) <= 2048 and _SAFE_URL.match(url) else None

        # Adzuna sometimes estimates salaries; only real, stated figures are kept.
        predicted = str(raw.get("salary_is_predicted", "0")) == "1"
        salary_min = None if predicted else _money(raw.get("salary_min"))
        salary_max = None if predicted else _money(raw.get("salary_max"))
        if salary_min is not None and salary_max is not None and salary_min > salary_max:
            salary_min = salary_max = None
        has_salary = salary_min is not None or salary_max is not None

        return FoundJob(
            source_kind=self.kind,
            external_id=external_id,
            title=title,
            company=_clean(_display_name(raw.get("company")), 300) or "Company not listed",
            location=_clean(_display_name(raw.get("location")), 200) or None,
            description=_clean(raw.get("description"), 100_000) or title,
            description_is_partial=True,
            source_url=source_url,
            source_name="Adzuna",
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=self._currency if has_salary else None,
            salary_period="year" if has_salary else None,
            posted_at=_parse_date(raw.get("created")),
        )
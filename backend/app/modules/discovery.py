"""Automatic job discovery from licensed sources (decision A-12).

Searches run as the signed-in user, under the same per-user database rules
as everything else. Job sources are called outside database transactions.
"""

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import Connection, text

from app.modules.accounts import active_user_transaction
from app.modules.jobs import normalize_company, normalize_text, normalize_url
from app.sources.base import FoundJob, JobSource, SourceUnavailable

COOLDOWN = timedelta(minutes=10)
MAX_TITLES = 3
MAX_LOCATIONS = 2
MAX_QUERIES = 4
_OLDEST = datetime.min.replace(tzinfo=timezone.utc)

_INSERT_FOUND = text(
    "INSERT INTO jobpilot.jobs (user_id, title, company, location, work_mode, salary_min, "
    "salary_max, salary_currency, salary_period, description, source_url, source_name, "
    "duplicate_of_job_id, source_kind, external_id, posted_at, discovered_at, "
    "description_is_partial) "
    "VALUES (:user_id, :title, :company, :location, :work_mode, :salary_min, :salary_max, "
    ":salary_currency, :salary_period, :description, :source_url, :source_name, "
    ":duplicate_of_job_id, :source_kind, :external_id, :posted_at, now(), "
    ":description_is_partial) "
    "ON CONFLICT (user_id, source_kind, external_id) WHERE external_id IS NOT NULL "
    "DO NOTHING RETURNING id"
)


class DiscoveryNotReady(Exception):
    """Discovery can't run yet. The message is safe to show the user."""


class DiscoveryBusy(Exception):
    """A search ran moments ago. The message is safe to show the user."""


@dataclass
class SearchPlan:
    queries: list[tuple[str, str | None]]
    excluded_titles: list[str] = field(default_factory=list)
    excluded_companies: list[str] = field(default_factory=list)
    excluded_keywords: list[str] = field(default_factory=list)


def _unique(values) -> list[str]:
    seen: set[str] = set()
    result = []
    for value in values:
        cleaned = value.strip() if isinstance(value, str) else ""
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            result.append(cleaned)
    return result


def build_plan(row: dict) -> SearchPlan:
    """Preferences first; otherwise the confirmed profile."""
    titles = _unique(row.get("target_titles") or [])
    if not titles:
        experience = (row.get("verified_profile") or {}).get("experience") or []
        titles = _unique(
            [row.get("headline")] + [e.get("title") for e in experience if isinstance(e, dict)]
        )
    if not titles:
        raise DiscoveryNotReady(
            "Add a target job title in your preferences, or save your profile with a "
            "headline, so JobPilot knows what to search for."
        )
    locations = _unique(row.get("locations") or []) or _unique([row.get("current_location")])
    queries = [
        (title[:80], location)
        for title in titles[:MAX_TITLES]
        for location in (locations[:MAX_LOCATIONS] or [None])
    ]
    return SearchPlan(
        queries=queries[:MAX_QUERIES],
        excluded_titles=_unique(row.get("excluded_titles") or []),
        excluded_companies=_unique(row.get("excluded_companies") or []),
        excluded_keywords=_unique(row.get("excluded_keywords") or []),
    )


def title_matches(title: str, query: str) -> bool:
    """Every meaningful word of the search must appear in the job title."""
    words = [w for w in normalize_text(query).split() if len(w) > 2]
    haystack = normalize_text(title)
    return all(word in haystack for word in words)


def _has_phrase(haystack: str, phrase: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(phrase.lower())}(?!\w)", haystack) is not None


def is_excluded(job: FoundJob, plan: SearchPlan) -> bool:
    """Whole-word matching, so excluding 'intern' keeps 'International'."""
    title = job.title.lower()
    everything = f"{title} {job.company.lower()} {job.description.lower()}"
    company_key = normalize_company(job.company)
    return (
        any(_has_phrase(title, t) for t in plan.excluded_titles)
        or any(normalize_company(c) == company_key for c in plan.excluded_companies)
        or any(_has_phrase(everything, k) for k in plan.excluded_keywords)
    )


def load_plan(conn: Connection, user_id: UUID) -> SearchPlan:
    row = conn.execute(
        text(
            "SELECT p.headline, p.current_location, p.verified_profile, jp.target_titles, "
            "jp.locations, jp.excluded_titles, jp.excluded_companies, jp.excluded_keywords "
            "FROM jobpilot.profiles p "
            "JOIN jobpilot.job_preferences jp ON jp.user_id = p.user_id "
            "WHERE p.user_id = :u"
        ),
        {"u": user_id},
    ).mappings().one()
    return build_plan(dict(row))


def _check_not_busy(conn: Connection, user_id: UUID) -> None:
    seconds_left = conn.execute(
        text(
            "SELECT EXTRACT(EPOCH FROM (max(started_at) + CAST(:cooldown AS interval) - now())) "
            "FROM jobpilot.discovery_runs WHERE user_id = :u"
        ),
        {"u": user_id, "cooldown": f"{int(COOLDOWN.total_seconds())} seconds"},
    ).scalar_one()
    if seconds_left is not None and float(seconds_left) > 0:
        minutes = max(1, -(-int(float(seconds_left)) // 60))
        raise DiscoveryBusy(
            f"JobPilot searched moments ago. You can search again in "
            f"{minutes} minute{'' if minutes == 1 else 's'}."
        )


def _save_jobs(conn: Connection, user_id: UUID, candidates: list[FoundJob]) -> tuple[int, int]:
    """Insert new listings; skip ones already seen; flag likely duplicates."""
    existing = conn.execute(
        text(
            "SELECT id, title, company, location, source_url, source_kind, external_id "
            "FROM jobpilot.jobs WHERE user_id = :u ORDER BY created_at, id"
        ),
        {"u": user_id},
    ).all()
    seen_external = {(r.source_kind, r.external_id) for r in existing if r.external_id}
    by_url: dict[str, UUID] = {}
    by_role_and_place: dict[tuple[str, str, str], UUID] = {}
    by_role_only: dict[tuple[str, str], UUID] = {}

    def remember(job_id: UUID, title: str, company: str, location: str | None, url: str | None):
        url_key = normalize_url(url)
        if url_key:
            by_url.setdefault(url_key, job_id)
        role = (normalize_company(company), normalize_text(title))
        if location:
            by_role_and_place.setdefault((*role, normalize_text(location)), job_id)
        else:
            by_role_only.setdefault(role, job_id)

    for row in existing:
        remember(row.id, row.title, row.company, row.location, row.source_url)

    new_count = seen_count = 0
    for job in sorted(candidates, key=lambda j: j.posted_at or _OLDEST):
        if (job.source_kind, job.external_id) in seen_external:
            seen_count += 1
            continue
        role = (normalize_company(job.company), normalize_text(job.title))
        duplicate_of = (
            (by_url.get(normalize_url(job.source_url)) if job.source_url else None)
            or (by_role_and_place.get((*role, normalize_text(job.location))) if job.location else None)
            or by_role_only.get(role)
        )
        job_id = conn.execute(
            _INSERT_FOUND, {**asdict(job), "user_id": user_id, "duplicate_of_job_id": duplicate_of}
        ).scalar_one_or_none()
        if job_id is None:
            seen_count += 1
            continue
        new_count += 1
        seen_external.add((job.source_kind, job.external_id))
        remember(job_id, job.title, job.company, job.location, job.source_url)
    return new_count, seen_count


def run_discovery(user_id: UUID, sources: list[JobSource]) -> dict:
    if not sources:
        raise DiscoveryNotReady("No job sources are set up yet.")

    with active_user_transaction(user_id) as conn:
        _check_not_busy(conn, user_id)
        plan = load_plan(conn, user_id)
        summary = "; ".join(f"{what} in {where}" if where else what for what, where in plan.queries)
        run_id = conn.execute(
            text("INSERT INTO jobpilot.discovery_runs (user_id, query_summary) "
                 "VALUES (:u, :q) RETURNING id"),
            {"u": user_id, "q": summary[:500]},
        ).scalar_one()

    found: dict[tuple[str, str], FoundJob] = {}
    off_target: set[tuple[str, str]] = set()
    errors: list[str] = []
    for source in sources:
        for what, where in plan.queries:
            try:
                for job in source.search(what, where):
                    key = (job.source_kind, job.external_id)
                    if title_matches(job.title, what):
                        found.setdefault(key, job)
                    else:
                        off_target.add(key)
            except SourceUnavailable as exc:
                errors.append(str(exc))

    off_target -= set(found)
    candidates = [job for job in found.values() if not is_excluded(job, plan)]
    attempts = len(sources) * len(plan.queries)
    status = "failed" if len(errors) == attempts else "partial" if errors else "succeeded"
    error = "; ".join(dict.fromkeys(errors))[:500] or None

    with active_user_transaction(user_id) as conn:
        new_count, seen_count = _save_jobs(conn, user_id, candidates)
        conn.execute(
            text(
                "UPDATE jobpilot.discovery_runs SET finished_at = now(), status = :s, "
                "found_count = :f, new_count = :n, error = :e WHERE user_id = :u AND id = :id"
            ),
            {"s": status, "f": len(found), "n": new_count, "e": error, "u": user_id, "id": run_id},
        )

    return {
        "run_id": run_id,
        "status": status,
        "found": len(found),
        "new": new_count,
        "already_seen": seen_count,
        "excluded": len(found) - len(candidates),
        "off_target": len(off_target),
        "error": error,
    }


def discovery_status(conn: Connection, user_id: UUID) -> dict:
    last_run = conn.execute(
        text(
            "SELECT id, started_at, finished_at, status, query_summary, found_count, "
            "new_count, error FROM jobpilot.discovery_runs WHERE user_id = :u "
            "ORDER BY started_at DESC, id LIMIT 1"
        ),
        {"u": user_id},
    ).mappings().one_or_none()
    searched_recently = conn.execute(
        text(
            "SELECT EXISTS (SELECT 1 FROM jobpilot.discovery_runs WHERE user_id = :u "
            "AND status IN ('succeeded', 'partial') AND started_at > now() - interval '24 hours')"
        ),
        {"u": user_id},
    ).scalar_one()
    return {"last_run": dict(last_run) if last_run else None, "due": not searched_recently}
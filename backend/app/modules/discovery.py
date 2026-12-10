"""Automatic job discovery from licensed sources (decision A-12).

Searches run as the signed-in user, under the same per-user database rules
as everything else. Job sources are called outside database transactions.
"""

import json
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from sqlalchemy import Connection, text

from app.modules.accounts import active_user_transaction
from app.modules.jobs import normalize_company, normalize_text, normalize_url
from app.modules.titles import title_matches
from app.sources.base import FoundJob, JobSource, SourceUnavailable

COOLDOWN = timedelta(minutes=2)
MAX_TITLES = 4
MAX_LOCATIONS = 2
MAX_QUERIES = 6
BROAD_THRESHOLD = 5  # fewer precise matches than this triggers a broader search
_OLDEST = datetime.min.replace(tzinfo=timezone.utc)

_INSERT_FOUND = text(
    "INSERT INTO jobpilot.jobs (id, user_id, title, company, location, work_mode, salary_min, "
    "salary_max, salary_currency, salary_period, description, source_url, source_name, "
    "duplicate_of_job_id, source_kind, external_id, posted_at, discovered_at, "
    "description_is_partial) "
    "SELECT r.id, :u, r.title, r.company, r.location, r.work_mode, r.salary_min, r.salary_max, "
    "r.salary_currency, r.salary_period, r.description, r.source_url, r.source_name, "
    "r.duplicate_of_job_id, r.source_kind, r.external_id, r.posted_at, now(), "
    "r.description_is_partial "
    "FROM jsonb_to_recordset(CAST(:rows AS jsonb)) AS r(id uuid, title text, company text, "
    "location text, work_mode text, salary_min numeric, salary_max numeric, "
    "salary_currency text, salary_period text, description text, source_url text, "
    "source_name text, duplicate_of_job_id uuid, source_kind text, external_id text, "
    "posted_at timestamptz, description_is_partial boolean) "
    "ON CONFLICT (user_id, source_kind, external_id) WHERE external_id IS NOT NULL "
    "DO NOTHING RETURNING id"
)


class DiscoveryNotReady(Exception):
    """Discovery can't run yet. The message is safe to show the user."""


class DiscoveryBusy(Exception):
    """The same search ran moments ago. The message is safe to show the user."""


@dataclass
class SearchPlan:
    queries: list[tuple[str, str | None]]
    excluded_titles: list[str] = field(default_factory=list)
    excluded_companies: list[str] = field(default_factory=list)
    excluded_keywords: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        return "; ".join(f"{w} in {l}" if l else w for w, l in self.queries)[:500]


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


def _check_not_busy(conn: Connection, user_id: UUID, summary: str) -> None:
    """Only the same search is rate-limited; a changed search can run straight away."""
    last = conn.execute(
        text(
            "SELECT query_summary, EXTRACT(EPOCH FROM (started_at + CAST(:cooldown AS interval) "
            "- now())) AS seconds_left FROM jobpilot.discovery_runs WHERE user_id = :u "
            "ORDER BY started_at DESC, id LIMIT 1"
        ),
        {"u": user_id, "cooldown": f"{int(COOLDOWN.total_seconds())} seconds"},
    ).mappings().one_or_none()
    if last is None or last["query_summary"] != summary:
        return
    seconds_left = float(last["seconds_left"] or 0)
    if seconds_left > 0:
        minutes = max(1, math.ceil(seconds_left / 60))
        raise DiscoveryBusy(
            f"JobPilot ran this same search moments ago. You can run it again in "
            f"{minutes} minute{'' if minutes == 1 else 's'}, or change your titles or cities "
            "to search now."
        )


def _json_row(job: FoundJob) -> dict:
    row = asdict(job)
    row["posted_at"] = job.posted_at.isoformat() if job.posted_at else None
    return row


def _save_jobs(conn: Connection, user_id: UUID, candidates: list[FoundJob]) -> tuple[int, int]:
    """Insert new listings in one statement; skip ones already seen; flag likely duplicates."""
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

    rows = []
    seen_count = 0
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
        job_id = uuid4()
        rows.append({
            **_json_row(job),
            "id": str(job_id),
            "duplicate_of_job_id": str(duplicate_of) if duplicate_of else None,
        })
        seen_external.add((job.source_kind, job.external_id))
        remember(job_id, job.title, job.company, job.location, job.source_url)

    if not rows:
        return 0, seen_count
    inserted = conn.execute(_INSERT_FOUND, {"u": user_id, "rows": json.dumps(rows)}).scalars().all()
    return len(inserted), seen_count + (len(rows) - len(inserted))


def _collect(jobs: list[FoundJob], query: str, found: dict, off_target: set) -> int:
    matched = 0
    for job in jobs:
        key = (job.source_kind, job.external_id)
        if title_matches(job.title, query):
            found.setdefault(key, job)
            matched += 1
        else:
            off_target.add(key)
    return matched


def run_discovery(user_id: UUID, sources: list[JobSource]) -> dict:
    if not sources:
        raise DiscoveryNotReady("No job sources are set up yet.")

    with active_user_transaction(user_id) as conn:
        plan = load_plan(conn, user_id)
        _check_not_busy(conn, user_id, plan.summary)
        run_id = conn.execute(
            text("INSERT INTO jobpilot.discovery_runs (user_id, query_summary) "
                 "VALUES (:u, :q) RETURNING id"),
            {"u": user_id, "q": plan.summary},
        ).scalar_one()

    found: dict[tuple[str, str], FoundJob] = {}
    off_target: set[tuple[str, str]] = set()
    errors: list[str] = []
    failed_searches = 0
    for source in sources:
        broad = getattr(source, "search_broad", None)
        for what, where in plan.queries:
            try:
                matched = _collect(source.search(what, where), what, found, off_target)
            except SourceUnavailable as exc:
                errors.append(str(exc))
                failed_searches += 1
                continue
            if broad is not None and matched < BROAD_THRESHOLD:
                try:
                    _collect(broad(what, where), what, found, off_target)
                except SourceUnavailable as exc:
                    errors.append(str(exc))

    off_target -= set(found)
    candidates = [job for job in found.values() if not is_excluded(job, plan)]
    attempts = len(sources) * len(plan.queries)
    status = "failed" if failed_searches == attempts else "partial" if errors else "succeeded"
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
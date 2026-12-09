"""Hard requirements from the user's preferences, checked without AI.

A job that fails is kept but marked, with the exact reason. Anything the
listing doesn't state (salary, city, years) never counts against it.
"""

import re
from dataclasses import dataclass, field

from app.modules.jobs import normalize_company, normalize_text

CITY_ALIASES = {
    "bangalore": "bengaluru",
    "bombay": "mumbai",
    "madras": "chennai",
    "calcutta": "kolkata",
    "gurgaon": "gurugram",
    "poona": "pune",
    "trivandrum": "thiruvananthapuram",
    "new delhi": "delhi",
}
NOT_A_CITY = {"", "india", "anywhere", "multiple locations", "various locations"}
PERIODS_PER_YEAR = {"year": 1, "month": 12, "hour": 2080}
_REMOTE = re.compile(r"\b(?:remote|work from home|wfh)\b", re.IGNORECASE)
_YEARS = re.compile(
    r"\b(\d{1,2})\s*(?:\+|plus)?\s*(?:(?:-|to)\s*\d{1,2}\s*\+?\s*)?(?:years?|yrs?)\b",
    re.IGNORECASE,
)


@dataclass
class Eligibility:
    reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def eligible(self) -> bool:
        return not self.reasons


def _canonical_place(value: str) -> str:
    place = normalize_text(value)
    for alias, canonical in CITY_ALIASES.items():
        place = re.sub(rf"\b{alias}\b", canonical, place)
    return place


def _has_phrase(haystack: str, phrase: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(phrase.lower())}(?!\w)", haystack) is not None


def _money(amount: float, currency: str) -> str:
    return f"{currency} {amount:,.0f}"


def required_years(description: str) -> int | None:
    match = _YEARS.search(description or "")
    if not match:
        return None
    years = int(match.group(1))
    return years if 0 < years <= 40 else None


def _check_location(job: dict, prefs: dict, result: Eligibility) -> None:
    wanted = [w for w in (prefs.get("locations") or []) if w.strip()]
    if not wanted:
        return
    remote_ok = "remote" in (prefs.get("work_modes") or []) or any(
        _canonical_place(w) == "remote" for w in wanted
    )
    listing = f"{job['title']} {job.get('location') or ''} {(job.get('description') or '')[:3000]}"
    is_remote = job.get("work_mode") == "remote" or bool(_REMOTE.search(listing))
    if is_remote and remote_ok:
        return
    place = _canonical_place(job.get("location") or "")
    if place in NOT_A_CITY:
        result.notes.append("The listing doesn't name a city, so its location wasn't checked.")
        return
    cities = [_canonical_place(w) for w in wanted if _canonical_place(w) != "remote"]
    if any(city and city in place for city in cities):
        return
    result.reasons.append(f"It's in {job.get('location')}; you're looking in {', '.join(wanted)}.")


def _check_salary(job: dict, prefs: dict, result: Eligibility) -> None:
    floor = prefs.get("min_salary")
    if floor is None:
        return
    top = job.get("salary_max") if job.get("salary_max") is not None else job.get("salary_min")
    if top is None:
        return
    wanted_currency = prefs.get("salary_currency") or "INR"
    job_currency = job.get("salary_currency") or wanted_currency
    if job_currency != wanted_currency:
        result.notes.append(
            f"The salary is in {job_currency}, so it wasn't compared with your minimum."
        )
        return
    job_period = job.get("salary_period") or "year"
    wanted_period = prefs.get("salary_period") or "year"
    job_yearly = float(top) * PERIODS_PER_YEAR.get(job_period, 1)
    wanted_yearly = float(floor) * PERIODS_PER_YEAR.get(wanted_period, 1)
    if job_yearly < wanted_yearly:
        result.reasons.append(
            f"It pays up to {_money(float(top), job_currency)} a {job_period}; "
            f"your minimum is {_money(float(floor), wanted_currency)} a {wanted_period}."
        )


def _check_exclusions(job: dict, prefs: dict, result: Eligibility) -> None:
    title = job["title"].lower()
    everything = f"{title} {job['company'].lower()} {(job.get('description') or '').lower()}"
    for phrase in prefs.get("excluded_titles") or []:
        if _has_phrase(title, phrase):
            result.reasons.append(f'The title includes "{phrase}", which you excluded.')
            break
    company_key = normalize_company(job["company"])
    for company in prefs.get("excluded_companies") or []:
        if normalize_company(company) == company_key:
            result.reasons.append(f"{job['company']} is on your excluded companies list.")
            break
    for phrase in prefs.get("excluded_keywords") or []:
        if _has_phrase(everything, phrase):
            result.reasons.append(f'The listing mentions "{phrase}", which you excluded.')
            break


def _check_experience(job: dict, prefs: dict, profile_years, result: Eligibility) -> None:
    max_gap = prefs.get("max_experience_gap_years")
    if max_gap is None or profile_years is None:
        return
    needed = required_years(job.get("description") or "")
    if needed is None:
        return
    have = float(profile_years)
    if needed - have > float(max_gap):
        result.reasons.append(
            f"It asks for {needed}+ years of experience. You have {have:g}, "
            f"more than {float(max_gap):g} years short."
        )


def check_eligibility(job: dict, prefs: dict, profile_years) -> Eligibility:
    result = Eligibility()
    _check_location(job, prefs, result)
    _check_salary(job, prefs, result)
    _check_exclusions(job, prefs, result)
    _check_experience(job, prefs, profile_years, result)
    return result
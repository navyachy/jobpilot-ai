"""Job matching: requirement checks, evidence grounding, AI consent, batches, privacy."""

import pytest

from app.ai.provider import AIUnavailable, MockProvider
from app.api.routes import matching as matching_routes
from app.modules import matching
from app.modules.eligibility import check_eligibility
from app.modules.matching import ground_fit

PREFS = {
    "locations": ["Bengaluru"],
    "work_modes": ["hybrid"],
    "min_salary": 800000,
    "salary_currency": "INR",
    "salary_period": "year",
    "excluded_titles": ["intern"],
    "excluded_companies": [],
    "excluded_keywords": ["unpaid"],
    "max_experience_gap_years": 1,
}


def job(**changes):
    base = {
        "title": "Data Analyst", "company": "Acme", "location": "Bangalore, Karnataka",
        "work_mode": None, "description": "Analyse data.",
        "salary_min": None, "salary_max": None, "salary_currency": None, "salary_period": None,
    }
    base.update(changes)
    return base


def test_city_aliases_count_as_the_same_place():
    assert check_eligibility(job(), PREFS, 3).eligible


def test_other_cities_are_ineligible_with_a_reason():
    result = check_eligibility(job(location="Mumbai, Maharashtra"), PREFS, 3)
    assert not result.eligible
    assert "Mumbai" in result.reasons[0]


def test_country_only_location_is_kept_with_a_note():
    result = check_eligibility(job(location="India"), PREFS, 3)
    assert result.eligible
    assert result.notes


def test_remote_jobs_pass_only_when_remote_is_allowed():
    remote_job = job(location="Mumbai, Maharashtra", title="Data Analyst (Remote)")
    assert check_eligibility(remote_job, {**PREFS, "work_modes": ["hybrid", "remote"]}, 3).eligible
    assert not check_eligibility(remote_job, PREFS, 3).eligible


def test_salary_floor_uses_only_stated_salaries():
    low = job(salary_max=600000, salary_currency="INR", salary_period="year")
    monthly = job(salary_min=70000, salary_currency="INR", salary_period="month")
    assert not check_eligibility(low, PREFS, 3).eligible
    assert check_eligibility(monthly, PREFS, 3).eligible  # 70,000 x 12 = 840,000
    assert check_eligibility(job(), PREFS, 3).eligible  # no salary stated


def test_exclusions_and_experience_gap():
    assert not check_eligibility(job(title="Data Analyst Intern"), PREFS, 3).eligible
    assert not check_eligibility(job(description="This is an unpaid role."), PREFS, 3).eligible
    assert not check_eligibility(job(description="Requires 6+ years of experience."), PREFS, 3).eligible
    assert check_eligibility(job(description="Needs 3-5 years of experience."), PREFS, 3).eligible


REFS = {
    "S1": {"id": "s-1", "label": "SQL"},
    "E1": {"id": "e-1", "label": "Data Analyst at BrightCart"},
}


def test_fit_claims_need_real_evidence():
    raw = {
        "score": 90,
        "summary": "Good fit.",
        "matched": [
            {"requirement": "SQL", "evidence": ["S1"]},
            {"requirement": "Kubernetes", "evidence": ["S9"]},
            {"requirement": "Leadership", "evidence": []},
        ],
        "gaps": [
            {"requirement": "Tableau", "kind": "learn", "advice": "Take a short course.", "evidence": []},
            {"requirement": "Stakeholder management", "kind": "surface",
             "advice": "Mention your weekly reports for managers.", "evidence": ["E1"]},
            {"requirement": "Team lead", "kind": "surface", "advice": "Say you led a team.", "evidence": []},
        ],
    }
    result = ground_fit(raw, REFS)
    assert [m["requirement"] for m in result["matched"]] == ["SQL"]
    assert result["matched"][0]["evidence"][0]["label"] == "SQL"
    assert [g["requirement"] for g in result["gaps"]] == ["Tableau", "Stakeholder management"]
    assert result["removed_unsupported"] == 3
    assert result["fit"] == "strong"
    assert result["fit_score"] == 90


def test_no_evidence_means_no_good_fit():
    result = ground_fit({"score": 95, "summary": "", "matched": [], "gaps": []}, REFS)
    assert result["fit_score"] == 40
    assert result["fit"] == "weak"


class FailingProvider:
    name = "failing"

    def generate_json(self, **kwargs):
        raise AIUnavailable("busy")


@pytest.fixture(autouse=True)
def mock_ai(monkeypatch):
    monkeypatch.setattr(matching_routes, "get_ai_provider", lambda: MockProvider())


PROFILE = {
    "headline": "Data Analyst",
    "current_location": "Bengaluru",
    "years_experience": 3,
    "timezone": "UTC",
    "verified_profile": {
        "skills": [{"name": "SQL"}, {"name": "Power BI"}],
        "experience": [{
            "title": "Data Analyst", "company": "BrightCart Retail", "start": "Jun 2022",
            "end": "", "current": True, "highlights": ["Built weekly sales dashboards"],
        }],
    },
}


def setup_user(api, new_user, consent=False):
    headers = new_user()
    assert api.put("/api/profile", headers=headers, json=PROFILE).status_code == 200
    prefs = {"locations": ["Bengaluru"], "work_modes": ["hybrid"]}
    assert api.put("/api/preferences", headers=headers, json=prefs).status_code == 200
    if consent:
        api.put("/api/profile/ai-consent", headers=headers, json={"consent": True})
    near = api.post("/api/jobs", headers=headers, json={
        "title": "Data Analyst", "company": "Acme", "location": "Bangalore, Karnataka",
        "description": "We use SQL and Power BI dashboards daily.",
    }).json()
    far = api.post("/api/jobs", headers=headers, json={
        "title": "Data Analyst", "company": "Beta", "location": "Mumbai, Maharashtra",
        "description": "SQL reporting.",
    }).json()
    return headers, near, far


def test_requirements_are_checked_without_ai(api, new_user):
    headers, near, far = setup_user(api, new_user)
    result = api.post("/api/matching/run", headers=headers).json()
    assert result["ai_state"] == "off"
    assert (result["eligible"], result["ineligible"], result["fit_assessed"]) == (1, 1, 0)

    by_company = {j["company"]: j for j in api.get("/api/jobs", headers=headers).json()}
    assert by_company["Acme"]["eligibility"] == "eligible"
    assert by_company["Acme"]["fit"] == "not_assessed"
    assert by_company["Beta"]["eligibility"] == "ineligible"
    detail = api.get(f"/api/jobs/{far['id']}", headers=headers).json()
    assert "Mumbai" in detail["assessment"]["eligibility_reasons"][0]


def test_fit_is_scored_with_evidence_when_ai_is_on(api, new_user):
    headers, near, far = setup_user(api, new_user, consent=True)
    result = api.post("/api/matching/run", headers=headers).json()
    assert result["ai_state"] == "on"
    assert result["fit_assessed"] == 1  # only the eligible job
    assert result["remaining"] == 0

    assessment = api.get(f"/api/jobs/{near['id']}", headers=headers).json()["assessment"]
    assert assessment["fit"] == "strong"
    assert assessment["fit_score"] == 75
    labels = {e["label"] for m in assessment["matched"] for e in m["evidence"]}
    assert labels == {"SQL", "Power BI"}


def test_changing_preferences_rechecks_requirements(api, new_user):
    headers, near, far = setup_user(api, new_user)
    api.post("/api/matching/run", headers=headers)
    api.put("/api/preferences", headers=headers,
            json={"locations": ["Bengaluru", "Mumbai"], "work_modes": ["hybrid"]})
    result = api.post("/api/matching/run", headers=headers).json()
    assert result["eligibility_checked"] == 2
    assert result["eligible"] == 2


def test_ai_outage_is_recorded_and_not_retried_at_once(api, new_user, monkeypatch):
    headers, near, far = setup_user(api, new_user, consent=True)
    monkeypatch.setattr(matching_routes, "get_ai_provider", lambda: FailingProvider())
    first = api.post("/api/matching/run", headers=headers).json()
    assert first["fit_failed"] == 1
    second = api.post("/api/matching/run", headers=headers).json()
    assert (second["fit_failed"], second["fit_assessed"]) == (0, 0)
    assessment = api.get(f"/api/jobs/{near['id']}", headers=headers).json()["assessment"]
    assert assessment["ai_status"] == "failed"


def test_matching_runs_in_batches(api, new_user, monkeypatch):
    headers, near, far = setup_user(api, new_user, consent=True)
    api.put("/api/preferences", headers=headers, json={"locations": ["Bengaluru", "Mumbai"]})
    monkeypatch.setattr(matching, "BATCH_SIZE", 1)
    first = api.post("/api/matching/run", headers=headers).json()
    assert (first["fit_assessed"], first["remaining"]) == (1, 1)
    second = api.post("/api/matching/run", headers=headers).json()
    assert (second["fit_assessed"], second["remaining"]) == (1, 0)


def test_assessments_are_private(api, new_user):
    headers, near, far = setup_user(api, new_user)
    api.post("/api/matching/run", headers=headers)
    other = new_user()
    result = api.post("/api/matching/run", headers=other).json()
    assert (result["eligible"], result["ineligible"]) == (0, 0)
    assert api.get(f"/api/jobs/{near['id']}", headers=other).status_code == 404
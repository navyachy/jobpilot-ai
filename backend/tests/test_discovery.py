"""Job discovery: Adzuna parsing, search plans, exclusions, saving, isolation."""

from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.api.routes import discovery as discovery_routes
from app.modules import discovery
from app.modules.discovery import build_plan, is_excluded, title_matches
from app.sources.adzuna import AdzunaClient
from app.sources.base import FoundJob, SourceUnavailable

ADZUNA_PAYLOAD = {"results": [
    {
        "id": "4211", "title": "Data <strong>Analyst</strong>",
        "company": {"display_name": "Rentomojo"},
        "location": {"display_name": "Bangalore, Karnataka"},
        "description": "Analyse rental data &amp; build <strong>dashboards</strong>...",
        "redirect_url": "https://www.adzuna.in/land/ad/4211?se=x",
        "created": "2026-11-06T09:30:00Z",
        "salary_min": 600000, "salary_max": 900000, "salary_is_predicted": "0",
    },
    {
        "id": "4212", "title": "Senior Analyst", "company": {},
        "location": {"display_name": "Pune"}, "description": "",
        "redirect_url": "javascript:alert(1)", "created": "not a date",
        "salary_min": 1000000, "salary_is_predicted": "1",
    },
    {"title": "A job without an id"},
]}

PLAN_ROW = {
    "headline": "Data Analyst",
    "current_location": "Bengaluru",
    "verified_profile": {"experience": [{"title": "Junior Analyst"}]},
    "target_titles": [], "locations": [],
    "excluded_titles": [], "excluded_companies": [], "excluded_keywords": [],
}


def found(external_id, title, company, location="Bangalore, Karnataka",
          description="Analyse data and build dashboards."):
    return FoundJob(
        source_kind="adzuna", external_id=external_id, title=title, company=company,
        location=location, description=description, description_is_partial=True,
        source_url=f"https://www.adzuna.in/land/ad/{external_id}", source_name="Adzuna",
        salary_min=None, salary_max=None, salary_currency=None, salary_period=None,
        posted_at=None,
    )


class FakeSource:
    kind = "adzuna"

    def __init__(self, jobs=None, fail=False):
        self.jobs = jobs or []
        self.fail = fail
        self.calls = []

    def search(self, what, where):
        self.calls.append((what, where))
        if self.fail:
            raise SourceUnavailable("Adzuna: HTTP 503")
        return list(self.jobs)


class BroadSource(FakeSource):
    def __init__(self, broad_jobs):
        super().__init__([])
        self.broad_jobs = broad_jobs
        self.broad_calls = []

    def search_broad(self, what, where):
        self.broad_calls.append((what, where))
        return list(self.broad_jobs)


@pytest.fixture
def use_source(monkeypatch):
    def _use(source):
        monkeypatch.setattr(discovery_routes, "get_job_sources", lambda: [source])
        return source
    return _use


def ready_user(api, new_user):
    headers = new_user()
    response = api.put("/api/profile", headers=headers, json={
        "headline": "Data Analyst", "current_location": "Bengaluru", "timezone": "UTC",
    })
    assert response.status_code == 200, response.text
    return headers


def test_adzuna_results_are_parsed_safely():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(dict(request.url.params))
        seen["path"] = request.url.path
        return httpx.Response(200, json=ADZUNA_PAYLOAD)

    client = AdzunaClient("id", "key", "in", client=httpx.Client(transport=httpx.MockTransport(handler)))
    jobs = client.search("data analyst", "Bengaluru")

    assert seen["path"] == "/v1/api/jobs/in/search/1"
    assert seen["title_only"] == "data analyst"
    assert seen["sort_by"] == "date"
    assert seen["max_days_old"] == "14"
    assert seen["where"] == "Bengaluru"

    first, second = jobs
    assert first.title == "Data Analyst"
    assert first.description == "Analyse rental data & build dashboards..."
    assert (first.salary_min, first.salary_max, first.salary_currency) == (600000, 900000, "INR")
    assert first.posted_at == datetime(2026, 11, 6, 9, 30, tzinfo=timezone.utc)
    assert first.description_is_partial is True
    assert first.source_url.startswith("https://www.adzuna.in/")

    assert second.company == "Company not listed"
    assert second.description == "Senior Analyst"
    assert second.source_url is None  # unsafe link dropped
    assert second.posted_at is None
    assert second.salary_min is None  # predicted salaries are not shown


def test_adzuna_broad_search_uses_expanded_words_and_30_days():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(dict(request.url.params))
        return httpx.Response(200, json={"results": []})

    client = AdzunaClient("id", "key", client=httpx.Client(transport=httpx.MockTransport(handler)))
    client.search_broad("Admin Head", "Pune")
    assert seen["what"] == "administration head"
    assert seen["max_days_old"] == "30"
    assert "title_only" not in seen


def test_adzuna_outage_raises_source_unavailable():
    client = AdzunaClient(
        "id", "key", client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    )
    with pytest.raises(SourceUnavailable):
        client.search("data analyst", None)


def test_search_plan_uses_preferences_then_profile():
    assert build_plan(PLAN_ROW).queries == [
        ("Data Analyst", "Bengaluru"), ("Junior Analyst", "Bengaluru"),
    ]
    with_preferences = {**PLAN_ROW, "target_titles": ["Business Analyst"], "locations": ["Pune", "Remote"]}
    assert build_plan(with_preferences).queries == [
        ("Business Analyst", "Pune"), ("Business Analyst", "Remote"),
    ]


def test_excluded_jobs_are_filtered_by_whole_words():
    plan = build_plan({
        **PLAN_ROW,
        "excluded_titles": ["intern"],
        "excluded_companies": ["Acme Pvt Ltd"],
        "excluded_keywords": ["unpaid"],
    })
    assert is_excluded(found("1", "Data Analyst Intern", "Beta"), plan)
    assert is_excluded(found("2", "Data Analyst", "ACME"), plan)
    assert is_excluded(found("3", "Data Analyst", "Beta", description="This is an unpaid role"), plan)
    assert not is_excluded(found("4", "Data Analyst", "Beta", description="Internal tools team"), plan)


def test_title_matching_needs_every_search_word():
    assert title_matches("Senior Data Analyst", "Data Analyst")
    assert title_matches("Analyst, Global Data Management", "Data Analyst")
    assert not title_matches("Structural Engineer", "Data Analyst")
    assert not title_matches("Data Engineer", "Data Analyst")


def test_title_variants_count_as_the_same_title():
    assert title_matches("Head - Administration", "Admin Head")
    assert title_matches("Sr. Data Analysts", "Senior Data Analyst")
    assert not title_matches("Data Analytics Lead", "Data Analyst")


def test_discovery_adds_new_jobs_and_skips_seen_ones(api, new_user, use_source, monkeypatch):
    headers = ready_user(api, new_user)
    source = use_source(FakeSource([
        found("a1", "Data Analyst", "Rentomojo"),
        found("a2", "Senior Data Analyst", "GreedyGame"),
    ]))

    first = api.post("/api/discovery/run", headers=headers)
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "succeeded"
    assert first.json()["new"] == 2
    assert source.calls == [("Data Analyst", "Bengaluru")]

    jobs = api.get("/api/jobs", headers=headers).json()
    assert len(jobs) == 2
    assert {j["source_kind"] for j in jobs} == {"adzuna"}

    assert api.post("/api/discovery/run", headers=headers).status_code == 429  # same search, too soon

    monkeypatch.setattr(discovery, "COOLDOWN", timedelta(0))
    again = api.post("/api/discovery/run", headers=headers).json()
    assert again["new"] == 0
    assert again["already_seen"] == 2


def test_changed_search_skips_the_wait(api, new_user, use_source):
    headers = ready_user(api, new_user)
    use_source(FakeSource([found("a1", "Data Analyst", "Rentomojo")]))
    assert api.post("/api/discovery/run", headers=headers).status_code == 200
    assert api.post("/api/discovery/run", headers=headers).status_code == 429
    api.put("/api/preferences", headers=headers, json={"target_titles": ["BI Analyst"]})
    assert api.post("/api/discovery/run", headers=headers).status_code == 200


def test_thin_results_trigger_a_broader_search(api, new_user, use_source):
    headers = new_user()
    api.put("/api/profile", headers=headers, json={
        "headline": "Admin Head", "current_location": "Pune", "timezone": "UTC",
    })
    source = use_source(BroadSource([
        found("b1", "Head - Administration", "Acme", location="Pune"),
        found("b2", "Civil Engineer", "Beta", location="Pune"),
    ]))
    result = api.post("/api/discovery/run", headers=headers).json()
    assert source.broad_calls == [("Admin Head", "Pune")]
    assert (result["new"], result["off_target"]) == (1, 1)


def test_off_target_titles_are_not_saved(api, new_user, use_source):
    headers = ready_user(api, new_user)
    use_source(FakeSource([
        found("a1", "Data Analyst", "Rentomojo"),
        found("a2", "Structural Engineer", "Omterra"),
    ]))
    result = api.post("/api/discovery/run", headers=headers).json()
    assert result["new"] == 1
    assert result["off_target"] == 1
    assert [j["title"] for j in api.get("/api/jobs", headers=headers).json()] == ["Data Analyst"]


def test_same_role_from_another_source_is_flagged(api, new_user, use_source):
    headers = ready_user(api, new_user)
    manual = api.post("/api/jobs", headers=headers, json={
        "title": "Data Analyst", "company": "Rentomojo", "description": "Heard about it from a friend.",
    }).json()
    use_source(FakeSource([found("a1", "Data Analyst", "Rentomojo Pvt Ltd")]))

    assert api.post("/api/discovery/run", headers=headers).json()["new"] == 1
    discovered = [j for j in api.get("/api/jobs", headers=headers).json() if j["source_kind"] == "adzuna"]
    assert discovered[0]["duplicate_of_job_id"] == manual["id"]


def test_clearing_unreviewed_keeps_saved_and_manual_jobs(api, new_user, use_source):
    headers = ready_user(api, new_user)
    api.post("/api/jobs", headers=headers, json={
        "title": "Data Analyst", "company": "Manual Co", "description": "Added by hand.",
    })
    use_source(FakeSource([
        found("a1", "Data Analyst", "Rentomojo"),
        found("a2", "Senior Data Analyst", "GreedyGame"),
    ]))
    api.post("/api/discovery/run", headers=headers)
    by_company = {j["company"]: j for j in api.get("/api/jobs", headers=headers).json()}
    api.patch(f"/api/jobs/{by_company['GreedyGame']['id']}/decision",
              headers=headers, json={"decision": "saved"})

    result = api.post("/api/jobs/clear-unreviewed", headers=headers)
    assert result.status_code == 200
    assert result.json()["deleted"] == 1
    remaining = sorted(j["company"] for j in api.get("/api/jobs", headers=headers).json())
    assert remaining == ["GreedyGame", "Manual Co"]


def test_discovery_needs_something_to_search_for(api, new_user, use_source):
    use_source(FakeSource())
    response = api.post("/api/discovery/run", headers=new_user())
    assert response.status_code == 400
    assert "title" in response.json()["detail"]


def test_source_outage_is_recorded(api, new_user, use_source):
    headers = ready_user(api, new_user)
    use_source(FakeSource(fail=True))
    result = api.post("/api/discovery/run", headers=headers).json()
    assert result["status"] == "failed"
    assert "503" in result["error"]

    status = api.get("/api/discovery/status", headers=headers).json()
    assert status["last_run"]["status"] == "failed"
    assert status["due"] is True


def test_discovery_runs_are_private(api, new_user, use_source):
    owner = ready_user(api, new_user)
    other = new_user()
    use_source(FakeSource([found("a1", "Data Analyst", "Rentomojo")]))
    api.post("/api/discovery/run", headers=owner)

    theirs = api.get("/api/discovery/status", headers=other).json()
    assert theirs["last_run"] is None
    assert theirs["due"] is True
    assert theirs["sources"] == ["adzuna"]
    assert api.get("/api/jobs", headers=other).json() == []
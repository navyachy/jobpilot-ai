"""Application packs: drafts from the confirmed profile, claim review, consent, privacy."""

import pytest

from app.ai.provider import AIUnavailable, MockProvider
from app.api.routes import applications as application_routes
from app.modules.packs import review_pack, review_text

FACTS = (
    "Experience: Data Analyst at BrightCart. "
    "Achievements: Built weekly sales dashboards used by 40 managers"
)


def test_review_flags_embellishment_and_invented_numbers():
    draft = (
        "I led a team of 12 analysts. I built dashboards used by 40 managers. "
        "I increased revenue by 30%. My notice period is [your notice period]."
    )
    flags = review_text("cover_letter", draft, FACTS)
    assert [(f["terms"], f["numbers"]) for f in flags] == [(["led"], ["12"]), ([], ["30%"])]
    reviewed = review_pack({"summary": "", "cover_letter": draft, "answers": []}, FACTS)
    assert reviewed["placeholders"] == ["[your notice period]"]


class FakeProvider:
    name = "fake"

    def __init__(self, reply):
        self.reply = reply

    def generate_json(self, **kwargs):
        return self.reply


class FailingProvider:
    name = "failing"

    def generate_json(self, **kwargs):
        raise AIUnavailable("busy")


@pytest.fixture(autouse=True)
def mock_ai(monkeypatch):
    monkeypatch.setattr(application_routes, "get_ai_provider", lambda: MockProvider())


PROFILE = {
    "headline": "Data Analyst",
    "years_experience": 3,
    "notice_period_days": 30,
    "timezone": "UTC",
    "verified_profile": {
        "skills": [{"name": "SQL"}, {"name": "Power BI"}],
        "experience": [{
            "title": "Data Analyst", "company": "BrightCart Retail", "start": "Jun 2022",
            "end": "", "current": True,
            "highlights": ["Built weekly sales dashboards used by 40 managers"],
        }],
    },
}


def setup_application(api, new_user, consent=True, profile=True):
    headers = new_user()
    if profile:
        assert api.put("/api/profile", headers=headers, json=PROFILE).status_code == 200
    if consent:
        api.put("/api/profile/ai-consent", headers=headers, json={"consent": True})
    job = api.post("/api/jobs", headers=headers, json={
        "title": "Data Analyst", "company": "Acme", "description": "SQL and Power BI reporting.",
    }).json()
    application = api.post("/api/applications", headers=headers, json={"job_id": job["id"]}).json()
    return headers, f"/api/applications/{application['id']}/pack"


def test_pack_is_written_from_the_profile_and_reviewed(api, new_user):
    headers, path = setup_application(api, new_user)
    assert api.get(path, headers=headers).json() is None

    response = api.post(path, headers=headers)
    assert response.status_code == 200, response.text
    pack = response.json()
    assert pack["cover_letter"].startswith("Dear Hiring Team,")
    assert len(pack["answers"]) == 3
    assert pack["flags"] == []
    assert pack["placeholders"] == ["[your notice period]", "[Your name]"]
    assert pack["edited_by_user"] is False
    assert api.get(path, headers=headers).json()["cover_letter"] == pack["cover_letter"]


def test_embellished_drafts_are_flagged(api, new_user, monkeypatch):
    headers, path = setup_application(api, new_user)
    monkeypatch.setattr(application_routes, "get_ai_provider", lambda: FakeProvider({
        "summary": "I build dashboards.",
        "cover_letter": "Dear Hiring Team,\n\nI led a team of 12 analysts at BrightCart Retail. "
                        "I built weekly sales dashboards used by 40 managers.\n\n[Your name]",
        "answers": [{"question": "Why this role?", "answer": "It uses SQL."}],
    }))
    pack = api.post(path, headers=headers).json()
    assert len(pack["flags"]) == 1
    assert pack["flags"][0]["terms"] == ["led"]
    assert pack["flags"][0]["numbers"] == ["12"]


def test_user_edits_are_rechecked(api, new_user):
    headers, path = setup_application(api, new_user)
    api.post(path, headers=headers)
    edited = api.put(path, headers=headers, json={
        "summary": "", "cover_letter": "I managed a 20 person team.", "answers": [],
    }).json()
    assert edited["edited_by_user"] is True
    assert edited["flags"][0]["terms"] == ["managed"]
    assert edited["flags"][0]["numbers"] == ["20"]


def test_pack_needs_ai_consent(api, new_user):
    headers, path = setup_application(api, new_user, consent=False)
    assert api.post(path, headers=headers).status_code == 403


def test_pack_needs_a_confirmed_profile(api, new_user):
    headers, path = setup_application(api, new_user, profile=False)
    assert api.post(path, headers=headers).status_code == 409


def test_busy_ai_saves_nothing(api, new_user, monkeypatch):
    headers, path = setup_application(api, new_user)
    monkeypatch.setattr(application_routes, "get_ai_provider", lambda: FailingProvider())
    assert api.post(path, headers=headers).status_code == 503
    assert api.get(path, headers=headers).json() is None


def test_packs_are_private(api, new_user):
    headers, path = setup_application(api, new_user)
    api.post(path, headers=headers)
    other = new_user()
    assert api.get(path, headers=other).status_code == 404
    assert api.post(path, headers=other).status_code == 404
    assert api.put(path, headers=other, json={"summary": "x"}).status_code == 404
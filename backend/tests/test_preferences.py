"""Job preferences: defaults, saving, validation, use in discovery, privacy."""

import pytest

from app.api.routes import discovery as discovery_routes

GOOD = {
    "target_titles": ["Business Analyst", "business analyst"],
    "locations": ["Pune"],
    "work_modes": ["remote", "remote", "hybrid"],
    "min_salary": 800000,
    "salary_currency": "inr",
    "excluded_keywords": ["unpaid"],
}


class RecordingSource:
    kind = "adzuna"

    def __init__(self):
        self.calls = []

    def search(self, what, where):
        self.calls.append((what, where))
        return []


def test_new_user_gets_sensible_defaults(api, new_user):
    prefs = api.get("/api/preferences", headers=new_user()).json()
    assert prefs["target_titles"] == []
    assert prefs["salary_period"] == "year"
    assert prefs["daily_review_cap"] == 20
    assert prefs["min_match_threshold"] == 0


def test_saved_preferences_are_cleaned_and_drive_discovery(api, new_user, monkeypatch):
    headers = new_user()
    response = api.put("/api/preferences", headers=headers, json=GOOD)
    assert response.status_code == 200, response.text
    saved = response.json()
    assert saved["target_titles"] == ["Business Analyst"]
    assert saved["work_modes"] == ["remote", "hybrid"]
    assert saved["salary_currency"] == "INR"
    assert saved["min_salary"] == 800000

    source = RecordingSource()
    monkeypatch.setattr(discovery_routes, "get_job_sources", lambda: [source])
    assert api.post("/api/discovery/run", headers=headers).status_code == 200
    assert source.calls == [("Business Analyst", "Pune")]


@pytest.mark.parametrize("changes", [
    {"work_modes": ["sometimes"]},
    {"daily_review_cap": 0},
    {"min_match_threshold": 101},
], ids=["bad-work-mode", "zero-cap", "threshold-over-100"])
def test_invalid_preferences_are_rejected(api, new_user, changes):
    response = api.put("/api/preferences", headers=new_user(), json={**GOOD, **changes})
    assert response.status_code == 422


def test_preferences_are_private(api, new_user):
    owner, other = new_user(), new_user()
    api.put("/api/preferences", headers=owner, json=GOOD)
    assert api.get("/api/preferences", headers=other).json()["target_titles"] == []
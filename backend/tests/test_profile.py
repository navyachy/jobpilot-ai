"""Confirming the profile, AI consent, and privacy."""

import pytest

PROFILE = {
    "full_name": "Priya Sharma",
    "headline": "Data Analyst",
    "current_location": "Bengaluru",
    "years_experience": 3,
    "notice_period_days": 30,
    "timezone": "Asia/Kolkata",
    "verified_profile": {
        "skills": [{"name": "SQL"}, {"name": "Power BI"}, {"name": "sql"}],
        "experience": [{
            "title": "Data Analyst", "company": "Acme Analytics",
            "start": "2021", "end": "2024",
            "highlights": ["Built weekly sales dashboards"],
        }],
        "education": [{"institution": "Delhi University", "degree": "B.Com", "end_year": "2020"}],
        "certifications": [{"name": "Google Data Analytics Certificate"}],
        "languages": ["English", "Hindi"],
    },
}


def test_confirming_the_profile_stores_it_with_ids(api, new_user):
    headers = new_user()
    assert api.get("/api/profile", headers=headers).json()["profile_confirmed_at"] is None

    response = api.put("/api/profile", headers=headers, json=PROFILE)
    assert response.status_code == 200, response.text
    saved = response.json()
    assert saved["profile_confirmed_at"] is not None
    assert saved["timezone"] == "Asia/Kolkata"
    assert [s["name"] for s in saved["verified_profile"]["skills"]] == ["SQL", "Power BI"]
    for key in ("skills", "experience", "education", "certifications"):
        assert all(item["id"] for item in saved["verified_profile"][key])
    assert api.get("/api/profile", headers=headers).json()["verified_profile"] == saved["verified_profile"]


def test_existing_item_ids_are_kept_when_saving_again(api, new_user):
    headers = new_user()
    first = api.put("/api/profile", headers=headers, json=PROFILE).json()
    sql = first["verified_profile"]["skills"][0]
    updated = {
        **PROFILE,
        "verified_profile": {**PROFILE["verified_profile"], "skills": [sql, {"name": "Python"}]},
    }
    second = api.put("/api/profile", headers=headers, json=updated).json()
    ids = [s["id"] for s in second["verified_profile"]["skills"]]
    assert ids[0] == sql["id"]
    assert ids[1] and ids[1] != sql["id"]


@pytest.mark.parametrize("changes", [
    {"timezone": "Mars/Olympus"},
    {"years_experience": -1},
    {"verified_profile": {"experience": [{"title": "", "company": "Acme"}]}},
    {"verified_profile": {"skills": [{"name": f"Skill {i}"} for i in range(101)]}},
], ids=["bad-timezone", "negative-years", "empty-title", "too-many-skills"])
def test_invalid_profile_is_rejected(api, new_user, changes):
    response = api.put("/api/profile", headers=new_user(), json={**PROFILE, **changes})
    assert response.status_code == 422


def test_ai_consent_is_off_by_default_and_can_be_changed(api, new_user):
    headers = new_user()
    assert api.get("/api/profile", headers=headers).json()["ai_consent"] is False
    on = api.put("/api/profile/ai-consent", headers=headers, json={"consent": True}).json()
    assert on["ai_consent"] is True
    assert on["ai_consent_at"] is not None
    off = api.put("/api/profile/ai-consent", headers=headers, json={"consent": False}).json()
    assert off["ai_consent"] is False


def test_profiles_are_private(api, new_user):
    owner, other = new_user(), new_user()
    api.put("/api/profile", headers=owner, json=PROFILE)
    theirs = api.get("/api/profile", headers=other).json()
    assert theirs["full_name"] is None
    assert theirs["verified_profile"] == {}
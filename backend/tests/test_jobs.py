"""Jobs API: entry, validation, duplicate flagging, decisions, isolation."""

import pytest

JOB = {
    "title": "Data Analyst",
    "company": "Acme Pvt Ltd",
    "description": "Analyse data and build dashboards.",
    "location": "Bengaluru",
    "work_mode": "hybrid",
    "salary_min": 800000,
    "salary_max": 1200000,
    "salary_currency": "inr",
    "salary_period": "year",
    "source_url": "https://careers.acme.example/jobs/42?utm_source=linkedin",
    "source_name": "Acme careers",
}


def test_create_and_get_job(api, new_user):
    headers = new_user()
    created = api.post("/api/jobs", json=JOB, headers=headers)
    assert created.status_code == 201, created.text
    job = created.json()
    assert job["salary_currency"] == "INR"
    assert job["salary_min"] == 800000
    assert job["decision"] == "undecided"
    assert job["duplicate_of_job_id"] is None

    listed = api.get("/api/jobs", headers=headers).json()
    assert [j["id"] for j in listed] == [job["id"]]
    assert "description" not in listed[0]

    detail = api.get(f"/api/jobs/{job['id']}", headers=headers).json()
    assert detail["description"] == JOB["description"]


@pytest.mark.parametrize("changes", [
    {"title": "   "},
    {"description": ""},
    {"source_url": "javascript:alert(1)"},
    {"salary_min": 2000000, "salary_max": 1000000},
    {"salary_min": -1},
    {"work_mode": "sometimes"},
    {"salary_currency": "RUPEES"},
])
def test_invalid_input_is_rejected(api, new_user, changes):
    response = api.post("/api/jobs", json={**JOB, **changes}, headers=new_user())
    assert response.status_code == 422


def test_likely_duplicates_are_flagged_not_merged(api, new_user):
    headers = new_user()
    original = api.post("/api/jobs", json=JOB, headers=headers).json()
    same_link = api.post("/api/jobs", headers=headers, json={
        **JOB, "title": "Analyst (Data)", "company": "Other",
        "source_url": "https://careers.acme.example/jobs/42/",
    }).json()
    same_role = api.post("/api/jobs", headers=headers, json={
        **JOB, "company": "ACME", "title": "data analyst", "source_url": None,
    }).json()
    different = api.post("/api/jobs", headers=headers, json={
        **JOB, "title": "Data Engineer", "source_url": None,
    }).json()

    assert same_link["duplicate_of_job_id"] == original["id"]
    assert same_role["duplicate_of_job_id"] == original["id"]
    assert different["duplicate_of_job_id"] is None
    assert len(api.get("/api/jobs", headers=headers).json()) == 4

    cleared = api.delete(f"/api/jobs/{same_role['id']}/duplicate-flag", headers=headers)
    assert cleared.status_code == 200
    assert cleared.json()["duplicate_of_job_id"] is None


def test_decisions_update_the_job_and_dashboard(api, new_user):
    headers = new_user()
    job = api.post("/api/jobs", json=JOB, headers=headers).json()
    url = f"/api/jobs/{job['id']}/decision"

    rejected = api.patch(url, json={"decision": "rejected", "rejection_reason": "Too far"},
                         headers=headers).json()
    assert rejected["decision"] == "rejected"
    assert rejected["rejection_reason"] == "Too far"

    saved = api.patch(url, json={"decision": "saved", "rejection_reason": "ignored"},
                      headers=headers).json()
    assert saved["decision"] == "saved"
    assert saved["rejection_reason"] is None

    summary = api.get("/api/me/summary", headers=headers).json()
    assert summary["jobs"]["saved"] == 1
    assert api.patch(url, json={"decision": "maybe"}, headers=headers).status_code == 422


def test_other_users_cannot_see_or_change_a_job(api, new_user):
    owner, other = new_user(), new_user()
    job = api.post("/api/jobs", json=JOB, headers=owner).json()
    path = f"/api/jobs/{job['id']}"

    assert api.get(path, headers=other).status_code == 404
    assert api.get("/api/jobs", headers=other).json() == []
    assert api.patch(f"{path}/decision", json={"decision": "saved"},
                     headers=other).status_code == 404
    assert api.delete(f"{path}/duplicate-flag", headers=other).status_code == 404
    assert api.delete(path, headers=other).status_code == 404

    # The same listing added by another user is not a duplicate of the owner's.
    copy = api.post("/api/jobs", json=JOB, headers=other).json()
    assert copy["duplicate_of_job_id"] is None
    assert api.get(path, headers=owner).json()["decision"] == "undecided"


def test_delete_job_clears_duplicate_flags_pointing_to_it(api, new_user):
    headers = new_user()
    original = api.post("/api/jobs", json=JOB, headers=headers).json()
    duplicate = api.post("/api/jobs", json=JOB, headers=headers).json()
    assert duplicate["duplicate_of_job_id"] == original["id"]

    assert api.delete(f"/api/jobs/{original['id']}", headers=headers).status_code == 204
    assert api.get(f"/api/jobs/{original['id']}", headers=headers).status_code == 404
    remaining = api.get(f"/api/jobs/{duplicate['id']}", headers=headers).json()
    assert remaining["duplicate_of_job_id"] is None


def test_uninitialised_account_is_rejected(api, make_headers):
    assert api.get("/api/jobs", headers=make_headers()).status_code == 403
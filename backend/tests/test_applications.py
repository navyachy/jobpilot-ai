"""Applications: start from a job, status history, follow-ups, privacy."""

from datetime import date, timedelta


def add_job(api, headers, title="Data Analyst", company="Acme"):
    response = api.post("/api/jobs", headers=headers, json={
        "title": title, "company": company, "description": "SQL dashboards.",
    })
    assert response.status_code == 201, response.text
    return response.json()


def start(api, headers, job):
    response = api.post("/api/applications", headers=headers, json={"job_id": job["id"]})
    assert response.status_code == 200, response.text
    return response.json()


def test_starting_an_application_saves_the_job_and_records_history(api, new_user):
    headers = new_user()
    job = add_job(api, headers)
    application = start(api, headers, job)
    assert application["created"] is True
    assert application["status"] == "preparing"
    assert application["job_title"] == "Data Analyst"
    assert [e["event_type"] for e in application["events"]] == ["created"]

    job_now = api.get(f"/api/jobs/{job['id']}", headers=headers).json()
    assert job_now["decision"] == "saved"
    assert job_now["application_id"] == application["id"]

    again = start(api, headers, job)
    assert again["created"] is False
    assert again["id"] == application["id"]


def test_marking_applied_sets_dates_and_history(api, new_user):
    headers = new_user()
    application = start(api, headers, add_job(api, headers))
    path = f"/api/applications/{application['id']}"

    applied = api.patch(path, headers=headers, json={"status": "applied"}).json()
    assert applied["status"] == "applied"
    applied_on = date.fromisoformat(applied["applied_on"])
    follow_up = date.fromisoformat(applied["next_follow_up_on"])
    assert follow_up - applied_on == timedelta(days=7)
    assert [(e["from_status"], e["to_status"]) for e in applied["events"]] == [
        (None, "preparing"), ("preparing", "applied"),
    ]

    rejected = api.patch(path, headers=headers, json={"status": "rejected"}).json()
    assert rejected["next_follow_up_on"] is None
    summary = api.get("/api/me/summary", headers=headers).json()
    assert summary["applications"]["rejected"] == 1


def test_follow_ups_due_today(api, new_user):
    headers = new_user()
    due = start(api, headers, add_job(api, headers, company="Due Co"))
    later = start(api, headers, add_job(api, headers, company="Later Co"))
    api.patch(f"/api/applications/{due['id']}", headers=headers, json={
        "status": "applied", "applied_on": "2026-01-01", "next_follow_up_on": "2026-01-08",
    })
    api.patch(f"/api/applications/{later['id']}", headers=headers, json={
        "status": "applied", "applied_on": "2026-01-01", "next_follow_up_on": "2099-01-01",
    })
    ids = [a["id"] for a in api.get("/api/applications/follow-ups", headers=headers).json()]
    assert ids == [due["id"]]


def test_notes_and_dates_can_be_edited_without_status_change(api, new_user):
    headers = new_user()
    application = start(api, headers, add_job(api, headers))
    updated = api.patch(f"/api/applications/{application['id']}", headers=headers,
                        json={"notes": "Spoke to the recruiter on Monday."}).json()
    assert updated["notes"] == "Spoke to the recruiter on Monday."
    assert updated["status"] == "preparing"
    assert len(updated["events"]) == 1


def test_invalid_status_is_rejected(api, new_user):
    headers = new_user()
    application = start(api, headers, add_job(api, headers))
    response = api.patch(f"/api/applications/{application['id']}", headers=headers,
                         json={"status": "hired"})
    assert response.status_code == 422


def test_jobs_with_applications_cannot_be_deleted(api, new_user):
    headers = new_user()
    job = add_job(api, headers)
    start(api, headers, job)
    assert api.delete(f"/api/jobs/{job['id']}", headers=headers).status_code == 409


def test_applications_are_private(api, new_user):
    owner, other = new_user(), new_user()
    job = add_job(api, owner)
    application = start(api, owner, job)
    path = f"/api/applications/{application['id']}"

    assert api.get(path, headers=other).status_code == 404
    assert api.patch(path, headers=other, json={"status": "applied"}).status_code == 404
    assert api.get("/api/applications", headers=other).json() == []
    assert api.post("/api/applications", headers=other, json={"job_id": job["id"]}).status_code == 404
    assert api.get("/api/applications/follow-ups", headers=other).json() == []
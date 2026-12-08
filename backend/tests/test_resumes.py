"""Resume upload, AI suggestions with consent, versions and isolation."""

from app.ai.provider import AIUnavailable, MockProvider
from app.api.routes import resumes as resume_routes

RESUME = (
    "Priya Sharma\n"
    "priya@example.com | +91 98765 43210\n"
    "Data Analyst at Acme Analytics, Bengaluru (2021 - 2024)\n"
    "Built weekly sales dashboards in Power BI used by 40 managers\n"
    "Skills: SQL, Python, Power BI, Excel\n"
)


def upload(api, headers, filename="resume.txt", content=RESUME, label=None):
    data = {"label": label} if label else {}
    return api.post(
        "/api/resumes",
        headers=headers,
        files={"file": (filename, content.encode(), "text/plain")},
        data=data,
    )


def give_consent(api, headers, value=True):
    response = api.put("/api/profile/ai-consent", headers=headers, json={"consent": value})
    assert response.status_code == 200, response.text


class FailingProvider:
    name = "failing"

    def generate_json(self, **kwargs):
        raise AIUnavailable("busy")


class RecordingProvider(MockProvider):
    def __init__(self):
        self.sent = []

    def generate_json(self, **kwargs):
        self.sent.append(kwargs["data"])
        return super().generate_json(**kwargs)


def test_upload_without_consent_stores_text_only(api, new_user):
    headers = new_user()
    response = upload(api, headers, label="Main resume")
    assert response.status_code == 201, response.text
    resume = response.json()
    assert resume["label"] == "Main resume"
    assert resume["file_type"] == "txt"
    assert resume["is_primary"] is True
    assert resume["suggestion_status"] == "not_requested"
    assert resume["suggested_profile"] is None
    assert "Acme Analytics" in resume["content_text"]

    listed = api.get("/api/resumes", headers=headers).json()
    assert len(listed) == 1
    assert "content_text" not in listed[0]


def test_upload_with_consent_creates_a_grounded_suggestion(api, new_user):
    headers = new_user()
    give_consent(api, headers)
    resume = upload(api, headers).json()
    assert resume["suggestion_status"] == "ready"
    assert set(resume["suggested_profile"]["skills"]) == {"SQL", "Python", "Power BI", "Excel"}
    assert resume["suggested_profile"]["removed_unsupported"] == 0


def test_ai_outage_is_recorded_and_can_be_retried(api, new_user, monkeypatch):
    headers = new_user()
    give_consent(api, headers)
    monkeypatch.setattr(resume_routes, "get_ai_provider", lambda: FailingProvider())
    resume = upload(api, headers).json()
    assert resume["suggestion_status"] == "failed"

    monkeypatch.setattr(resume_routes, "get_ai_provider", lambda: MockProvider())
    retried = api.post(f"/api/resumes/{resume['id']}/suggestion", headers=headers)
    assert retried.status_code == 200
    assert retried.json()["suggestion_status"] == "ready"


def test_suggestion_needs_consent(api, new_user):
    headers = new_user()
    resume = upload(api, headers).json()
    response = api.post(f"/api/resumes/{resume['id']}/suggestion", headers=headers)
    assert response.status_code == 403


def test_unusable_file_gets_a_helpful_message(api, new_user):
    response = upload(api, new_user(), filename="resume.doc")
    assert response.status_code == 422
    assert ".docx" in response.json()["detail"]


def test_at_most_three_resumes(api, new_user):
    headers = new_user()
    for _ in range(3):
        assert upload(api, headers).status_code == 201
    assert upload(api, headers).status_code == 409


def test_primary_resume_can_change_and_survives_deletion(api, new_user):
    headers = new_user()
    upload(api, headers, label="First")
    second = upload(api, headers, label="Second").json()
    assert second["is_primary"] is False

    listed = api.patch(f"/api/resumes/{second['id']}/primary", headers=headers).json()
    assert [r["label"] for r in listed if r["is_primary"]] == ["Second"]

    assert api.delete(f"/api/resumes/{second['id']}", headers=headers).status_code == 204
    remaining = api.get("/api/resumes", headers=headers).json()
    assert [(r["label"], r["is_primary"]) for r in remaining] == [("First", True)]


def test_other_users_cannot_reach_a_resume(api, new_user):
    owner, other = new_user(), new_user()
    resume = upload(api, owner).json()
    path = f"/api/resumes/{resume['id']}"
    give_consent(api, other)

    assert api.get(path, headers=other).status_code == 404
    assert api.get("/api/resumes", headers=other).json() == []
    assert api.patch(f"{path}/primary", headers=other).status_code == 404
    assert api.post(f"{path}/suggestion", headers=other).status_code == 404
    assert api.delete(path, headers=other).status_code == 404
    assert api.get(path, headers=owner).status_code == 200


def test_contact_details_never_reach_the_ai(api, new_user, monkeypatch):
    headers = new_user()
    give_consent(api, headers)
    recorder = RecordingProvider()
    monkeypatch.setattr(resume_routes, "get_ai_provider", lambda: recorder)
    upload(api, headers)
    sent = recorder.sent[0]
    for secret in ["priya@example.com", "98765", "Priya Sharma"]:
        assert secret not in sent
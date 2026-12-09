"""AI adapter: mock provider, grounding, redaction before sending, Gemini retry/fallback."""

import json

import httpx
import pytest

from app.ai.provider import AIUnavailable, GeminiProvider, MockProvider
from app.modules.profile_suggest import PROFILE_SCHEMA, ground_profile, suggest_profile

RESUME = """Priya Sharma
priya@example.com | +91 98765 43210
Data Analyst
Acme Analytics, Bengaluru (2021 - 2024)
- Built weekly sales dashboards in Power BI used by 40 managers
Skills: SQL, Python, Power BI, Excel
Certifications: Google Data Analytics Certificate
B.Com, Delhi University, 2020
"""


def test_mock_provider_finds_only_skills_in_the_text():
    result = MockProvider().generate_json(
        task="profile_suggestion", instructions="", data=RESUME, schema=PROFILE_SCHEMA
    )
    assert set(result["skills"]) == {"SQL", "Python", "Power BI", "Excel"}


def test_unsupported_facts_are_removed():
    raw = {
        "headline": "Data Analyst",
        "total_experience_years": 3,
        "skills": ["SQL", "Power BI", "Kubernetes", "sql"],
        "experience": [
            {
                "title": "Data Analyst", "company": "Acme Analytics", "start": "2021", "end": "2024",
                "highlights": [
                    "Built weekly sales dashboards in Power BI used by 40 managers",
                    "Led a team of 12 engineers",
                ],
            },
            {"title": "Senior Manager", "company": "Google", "start": "", "end": "", "highlights": []},
        ],
        "education": [
            {"institution": "Delhi University", "degree": "B.Com", "field": "", "end_year": "2020"},
            {"institution": "IIT Bombay", "degree": "B.Tech", "field": "", "end_year": ""},
        ],
        "certifications": ["Google Data Analytics Certificate", "AWS Solutions Architect"],
        "languages": ["[NAME]"],
    }
    result = ground_profile(raw, RESUME)
    assert result["skills"] == ["SQL", "Power BI"]
    assert [e["company"] for e in result["experience"]] == ["Acme Analytics"]
    assert result["experience"][0]["highlights"] == [
        "Built weekly sales dashboards in Power BI used by 40 managers"
    ]
    assert [e["institution"] for e in result["education"]] == ["Delhi University"]
    assert result["certifications"] == ["Google Data Analytics Certificate"]
    assert result["languages"] == []
    assert result["removed_unsupported"] == 6


class RecordingProvider:
    name = "recording"

    def __init__(self):
        self.calls = []

    def generate_json(self, **kwargs):
        self.calls.append(kwargs)
        return {"headline": "", "skills": ["SQL"], "experience": [], "education": [],
                "certifications": [], "languages": []}


def test_only_redacted_text_is_sent_to_the_ai():
    provider = RecordingProvider()
    result = suggest_profile(provider, RESUME, known_names=["Priya Sharma"])
    sent = provider.calls[0]["data"]
    assert "priya@example.com" not in sent
    assert "98765" not in sent
    assert "Priya" not in sent
    assert "[EMAIL]" in sent
    assert "untrusted" in provider.calls[0]["instructions"].lower()
    assert result["skills"] == ["SQL"]


def gemini_reply(payload: dict) -> httpx.Response:
    return httpx.Response(
        200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]}
    )


def make_gemini(handler, models=("primary", "fallback")) -> GeminiProvider:
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return GeminiProvider("test-key", list(models), client=client, retries=2, backoff_seconds=0)


def call(provider: GeminiProvider) -> dict:
    return provider.generate_json(task="t", instructions="i", data="d", schema={"type": "OBJECT"})


def test_gemini_retries_then_falls_back_to_the_next_model():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path.rsplit("/", 1)[-1])
        assert request.headers["x-goog-api-key"] == "test-key"
        if "primary" in request.url.path:
            return httpx.Response(503, json={"error": {}})
        return gemini_reply({"ok": True})

    assert call(make_gemini(handler)) == {"ok": True}
    assert seen == ["primary:generateContent"] * 3 + ["fallback:generateContent"]


def test_gemini_gives_up_when_every_model_is_busy():
    with pytest.raises(AIUnavailable):
        call(make_gemini(lambda request: httpx.Response(503)))


def test_gemini_does_not_retry_a_bad_request():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.path)
        return httpx.Response(400)

    with pytest.raises(AIUnavailable):
        call(make_gemini(handler))
    assert len(seen) == 2  # one try per model, no retries


def test_gemini_unreadable_reply_is_reported():
    with pytest.raises(AIUnavailable):
        call(make_gemini(lambda request: httpx.Response(200, json={"candidates": []})))


def test_reformatted_dates_and_present_are_understood():
    source = (
        "Data Analyst, BrightCart Retail (Jun 2022 - Present)\n"
        "Junior Analyst, Northwind (Jul 2021 - May 2022)"
    )
    base = {"headline": "", "skills": [], "education": [], "certifications": [], "languages": []}
    raw = {**base, "experience": [
        {"title": "Data Analyst", "company": "BrightCart Retail", "start": "June 2022",
         "end": "Present", "current": False, "highlights": []},
        {"title": "Junior Analyst", "company": "Northwind", "start": "07/2021",
         "end": "May 2022", "current": False, "highlights": []},
        {"title": "Data Analyst", "company": "BrightCart Retail", "start": "Jan 2019",
         "end": "", "current": False, "highlights": []},
    ]}
    first, second, invented = ground_profile(raw, source)["experience"]
    assert (first["start"], first["end"], first["current"]) == ("June 2022", "", True)
    assert (second["start"], second["end"], second["current"]) == ("07/2021", "May 2022", False)
    assert invented["start"] == ""  # 2019 is not in the resume
"""AI provider adapter (decision A-11: mock by default).

Callers must only pass redacted text. Resume and job text are sent as
data, separate from the instructions, and are never treated as instructions.
"""

import json
import logging
import re
import time
from functools import lru_cache
from typing import Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class AIUnavailable(Exception):
    """The AI service could not produce a usable result right now."""


class AIProvider(Protocol):
    name: str

    def generate_json(self, *, task: str, instructions: str, data: str, schema: dict) -> dict: ...


MOCK_SKILLS = (
    "Python", "SQL", "Excel", "Power BI", "Tableau", "JavaScript", "React", "Java",
    "AWS", "Machine Learning", "Communication", "Data Analysis",
)


class MockProvider:
    """Offline, deterministic stand-in used in development and tests."""

    name = "mock"

    def generate_json(self, *, task: str, instructions: str, data: str, schema: dict) -> dict:
        if task == "profile_suggestion":
            lowered = data.lower()
            return {
                "headline": "",
                "total_experience_years": None,
                "skills": [skill for skill in MOCK_SKILLS if skill.lower() in lowered],
                "experience": [],
                "education": [],
                "certifications": [],
                "languages": [],
            }
        if task == "job_fit":
            skills = re.findall(r"^\[(S\d+)\] Skill: (.+)$", data, re.MULTILINE)
            results = []
            for ref, block in re.findall(r'<job ref="(\d+)">(.*?)</job>', data, re.DOTALL):
                lowered_block = block.lower()
                matched = [
                    {"requirement": name, "evidence": [skill_ref]}
                    for skill_ref, name in skills
                    if name.lower() in lowered_block
                ]
                results.append({
                    "job_ref": int(ref),
                    "score": min(95, 45 + 15 * len(matched)),
                    "summary": "Mock assessment based on matching skills.",
                    "matched": matched,
                    "gaps": [],
                })
            return {"results": results}
        if task == "application_pack":
            title_match = re.search(r"^Title: (.+)$", data, re.MULTILINE)
            title = title_match.group(1) if title_match else "this"
            skills = [name for _, name in re.findall(r"^\[(S\d+)\] Skill: (.+)$", data, re.MULTILINE)][:3]
            skill_text = ", ".join(skills) if skills else "the skills in my profile"
            return {
                "summary": f"I am applying for the {title} role. My experience includes {skill_text}.",
                "cover_letter": (
                    f"Dear Hiring Team,\n\nI am applying for the {title} role. I work with "
                    f"{skill_text}. My notice period is [your notice period].\n\n[Your name]"
                ),
                "answers": [
                    {"question": "Why this role?", "answer": f"The role uses {skill_text}, which I work with."},
                    {"question": "What is your notice period?", "answer": "[your notice period]"},
                    {"question": "What relevant experience do you have?", "answer": f"I have worked with {skill_text}."},
                ],
            }
        raise AIUnavailable(f"The mock AI has no answer for task '{task}'.")


class GeminiProvider:
    """Google Gemini with retries on busy responses and fallback models."""

    name = "gemini"

    def __init__(
        self,
        api_key: str,
        models: list[str],
        *,
        client: httpx.Client | None = None,
        retries: int = 2,
        backoff_seconds: float = 2.0,
    ):
        if not models:
            raise ValueError("At least one Gemini model is required")
        self._api_key = api_key
        self._models = models
        self._client = client or httpx.Client(timeout=45)
        self._retries = retries
        self._backoff = backoff_seconds

    def generate_json(self, *, task: str, instructions: str, data: str, schema: dict) -> dict:
        body = {
            "systemInstruction": {"parts": [{"text": instructions}]},
            "contents": [{"role": "user", "parts": [{"text": f"<data>\n{data}\n</data>"}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseSchema": schema,
                "temperature": 0.1,
            },
        }
        last_error = "no attempt made"
        for model in self._models:
            for attempt in range(self._retries + 1):
                try:
                    response = self._client.post(
                        f"{GEMINI_BASE_URL}/{model}:generateContent",
                        headers={"x-goog-api-key": self._api_key},
                        json=body,
                    )
                except httpx.HTTPError as exc:
                    last_error = f"{model}: {type(exc).__name__}"
                else:
                    if response.status_code == 200:
                        return _parse_reply(response)
                    last_error = f"{model}: HTTP {response.status_code}"
                    if response.status_code not in RETRYABLE_STATUS:
                        break  # retrying the same model will not help
                if attempt < self._retries:
                    time.sleep(self._backoff * (attempt + 1))
            logger.warning("AI model unavailable (%s)", last_error)
        raise AIUnavailable(last_error)


def _parse_reply(response: httpx.Response) -> dict:
    try:
        text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
        result = json.loads(text)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise AIUnavailable("The AI returned an unreadable answer.") from exc
    if not isinstance(result, dict):
        raise AIUnavailable("The AI returned an unexpected answer.")
    return result


@lru_cache
def get_ai_provider() -> AIProvider:
    """The configured provider: mock unless AI_PROVIDER=gemini."""
    settings = get_settings()
    if settings.ai_provider == "gemini":
        if not settings.gemini_api_key:
            raise RuntimeError("AI_PROVIDER is gemini but GEMINI_API_KEY is missing")
        fallbacks = [
            m.strip() for m in settings.gemini_fallback_models.split(",")
            if m.strip() and m.strip() != settings.gemini_model
        ]
        return GeminiProvider(
            settings.gemini_api_key.get_secret_value(), [settings.gemini_model, *fallbacks]
        )
    return MockProvider()
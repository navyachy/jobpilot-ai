"""Check that the configured Gemini API key and model work.

Run from the backend folder:
    .\\.venv\\Scripts\\python.exe -m scripts.check_ai
"""

import httpx

from app.core.config import get_settings


def main() -> None:
    settings = get_settings()
    if not settings.gemini_api_key:
        raise SystemExit("GEMINI_API_KEY is missing from backend/.env")

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    response = httpx.post(
        url,
        headers={"x-goog-api-key": settings.gemini_api_key.get_secret_value()},
        json={"contents": [{"parts": [{"text": "Reply with exactly one word: ready"}]}]},
        timeout=60,
    )
    print("Model:", settings.gemini_model)
    print("HTTP", response.status_code)
    if response.status_code == 200:
        reply = response.json()["candidates"][0]["content"]["parts"][0]["text"]
        print("Reply:", reply.strip())
    else:
        print(response.text[:600])


if __name__ == "__main__":
    main()
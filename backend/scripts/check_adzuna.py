"""Check that the Adzuna API keys work with a small India search.

Run from the backend folder:
    .\\.venv\\Scripts\\python.exe -m scripts.check_adzuna
"""

import httpx

from app.core.config import get_settings


def main() -> None:
    settings = get_settings()
    if not (settings.adzuna_app_id and settings.adzuna_app_key):
        raise SystemExit("ADZUNA_APP_ID or ADZUNA_APP_KEY is missing from backend/.env")

    response = httpx.get(
        f"https://api.adzuna.com/v1/api/jobs/{settings.adzuna_country}/search/1",
        params={
            "app_id": settings.adzuna_app_id,
            "app_key": settings.adzuna_app_key.get_secret_value(),
            "what": "data analyst",
            "where": "Bengaluru",
            "results_per_page": 5,
            "content-type": "application/json",
        },
        timeout=30,
    )
    print("HTTP", response.status_code)
    if response.status_code != 200:
        print(response.text[:500])
        return
    data = response.json()
    print("Matching jobs:", data.get("count"))
    for job in data.get("results", []):
        company = (job.get("company") or {}).get("display_name", "?")
        location = (job.get("location") or {}).get("display_name", "?")
        posted = (job.get("created") or "")[:10]
        print(f"- {job.get('title')} | {company} | {location} | {posted}")


if __name__ == "__main__":
    main()
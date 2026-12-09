"""The user's job preferences."""

from uuid import UUID

from sqlalchemy import Connection, text

COLUMNS = (
    "target_titles, industries, locations, work_modes, min_salary, salary_currency, "
    "salary_period, excluded_titles, excluded_companies, excluded_keywords, "
    "max_experience_gap_years, min_match_threshold, daily_review_cap, updated_at"
)
LIST_FIELDS = (
    "target_titles", "industries", "locations", "work_modes",
    "excluded_titles", "excluded_companies", "excluded_keywords",
)


def load_preferences(conn: Connection, user_id: UUID) -> dict:
    row = conn.execute(
        text(f"SELECT {COLUMNS} FROM jobpilot.job_preferences WHERE user_id = :u"),
        {"u": user_id},
    ).mappings().one()
    return dict(row)


def save_preferences(conn: Connection, user_id: UUID, data: dict) -> dict:
    assignments = ", ".join(
        f"{name} = CAST(:{name} AS text[])" if name in LIST_FIELDS else f"{name} = :{name}"
        for name in data
    )
    conn.execute(
        text(f"UPDATE jobpilot.job_preferences SET {assignments} WHERE user_id = :u"),
        {**data, "u": user_id},
    )
    return load_preferences(conn, user_id)
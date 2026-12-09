"""The user's profile: details, confirmed profile and AI consent."""

import json
from uuid import UUID

from sqlalchemy import Connection, text

PROFILE_COLUMNS = (
    "full_name, headline, current_location, years_experience, notice_period_days, "
    "timezone, verified_profile, profile_confirmed_at, ai_consent, ai_consent_at"
)


def load_profile(conn: Connection, user_id: UUID) -> dict:
    row = conn.execute(
        text(f"SELECT {PROFILE_COLUMNS} FROM jobpilot.profiles WHERE user_id = :u"),
        {"u": user_id},
    ).mappings().one()
    return dict(row)


def set_ai_consent(conn: Connection, user_id: UUID, consent: bool) -> dict:
    conn.execute(
        text("UPDATE jobpilot.profiles SET ai_consent = :c, ai_consent_at = now() "
             "WHERE user_id = :u"),
        {"c": consent, "u": user_id},
    )
    return load_profile(conn, user_id)


def save_profile(conn: Connection, user_id: UUID, details: dict, verified_profile: dict) -> dict:
    """Store the user-confirmed profile and mark it confirmed now."""
    conn.execute(
        text(
            "UPDATE jobpilot.profiles SET full_name = :full_name, headline = :headline, "
            "current_location = :current_location, years_experience = :years_experience, "
            "notice_period_days = :notice_period_days, timezone = :timezone, "
            "verified_profile = CAST(:verified AS jsonb), profile_confirmed_at = now() "
            "WHERE user_id = :u"
        ),
        {**details, "verified": json.dumps(verified_profile), "u": user_id},
    )
    return load_profile(conn, user_id)
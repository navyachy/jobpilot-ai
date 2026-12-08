"""The user's profile: details, confirmed profile and AI consent."""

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
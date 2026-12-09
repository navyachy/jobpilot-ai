"""The signed-in user's job preferences."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.core.auth import get_current_user_id
from app.modules import preferences as preference_service
from app.modules.accounts import active_user_transaction

router = APIRouter(prefix="/api/preferences", tags=["preferences"])

Phrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
WorkMode = Literal["remote", "hybrid", "onsite"]


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result = []
    for value in values:
        if value.lower() not in seen:
            seen.add(value.lower())
            result.append(value)
    return result


class PreferencesIn(BaseModel):
    target_titles: list[Phrase] = Field(default_factory=list, max_length=50)
    industries: list[Phrase] = Field(default_factory=list, max_length=50)
    locations: list[Phrase] = Field(default_factory=list, max_length=50)
    work_modes: list[WorkMode] = Field(default_factory=list, max_length=3)
    min_salary: float | None = Field(default=None, ge=0, le=9_999_999_999)
    salary_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    salary_period: Literal["year", "month", "hour"] = "year"
    excluded_titles: list[Phrase] = Field(default_factory=list, max_length=100)
    excluded_companies: list[Phrase] = Field(default_factory=list, max_length=100)
    excluded_keywords: list[Phrase] = Field(default_factory=list, max_length=100)
    max_experience_gap_years: float | None = Field(default=None, ge=0, le=30)
    min_match_threshold: int = Field(default=0, ge=0, le=100)
    daily_review_cap: int = Field(default=20, ge=1, le=500)

    @field_validator("salary_currency", mode="before")
    @classmethod
    def uppercase_currency(cls, value):
        if isinstance(value, str):
            value = value.strip().upper()
            return value or None
        return value

    @model_validator(mode="after")
    def remove_repeats(self):
        for name in ("target_titles", "industries", "locations", "work_modes",
                     "excluded_titles", "excluded_companies", "excluded_keywords"):
            setattr(self, name, _dedupe(getattr(self, name)))
        return self


class PreferencesOut(BaseModel):
    target_titles: list[str]
    industries: list[str]
    locations: list[str]
    work_modes: list[str]
    min_salary: float | None
    salary_currency: str | None
    salary_period: str
    excluded_titles: list[str]
    excluded_companies: list[str]
    excluded_keywords: list[str]
    max_experience_gap_years: float | None
    min_match_threshold: int
    daily_review_cap: int
    updated_at: datetime


@router.get("", response_model=PreferencesOut)
def get_preferences(user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        return preference_service.load_preferences(conn, user_id)


@router.put("", response_model=PreferencesOut)
def save_preferences(body: PreferencesIn, user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        return preference_service.save_preferences(conn, user_id, body.model_dump())
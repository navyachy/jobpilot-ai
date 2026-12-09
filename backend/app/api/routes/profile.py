"""The signed-in user's profile, confirmed profile, and AI consent."""

from datetime import datetime
from typing import Annotated
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.core.auth import get_current_user_id
from app.modules import profile as profile_service
from app.modules.accounts import active_user_transaction

router = APIRouter(prefix="/api/profile", tags=["profile"])

Highlight = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Language = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class NamedItem(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: UUID | None = None
    name: str = Field(min_length=1, max_length=120)


class ExperienceItem(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: UUID | None = None
    title: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=200)
    start: str = Field(default="", max_length=40)
    end: str = Field(default="", max_length=40)
    current: bool = False
    highlights: list[Highlight] = Field(default_factory=list, max_length=12)


class EducationItem(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    id: UUID | None = None
    institution: str = Field(min_length=1, max_length=200)
    degree: str = Field(default="", max_length=200)
    field: str = Field(default="", max_length=200)
    end_year: str = Field(default="", max_length=10)


class VerifiedProfile(BaseModel):
    skills: list[NamedItem] = Field(default_factory=list, max_length=100)
    experience: list[ExperienceItem] = Field(default_factory=list, max_length=20)
    education: list[EducationItem] = Field(default_factory=list, max_length=10)
    certifications: list[NamedItem] = Field(default_factory=list, max_length=30)
    languages: list[Language] = Field(default_factory=list, max_length=15)

    def to_document(self) -> dict:
        """Give every item a permanent ID and drop case-insensitive duplicates."""
        data = self.model_dump(mode="json")
        for key in ("skills", "experience", "education", "certifications"):
            for item in data[key]:
                item["id"] = item["id"] or str(uuid4())
        for key in ("skills", "certifications"):
            seen: set[str] = set()
            unique = []
            for item in data[key]:
                name = item["name"].lower()
                if name not in seen:
                    seen.add(name)
                    unique.append(item)
            data[key] = unique
        seen_languages: set[str] = set()
        data["languages"] = [
            lang for lang in data["languages"]
            if not (lang.lower() in seen_languages or seen_languages.add(lang.lower()))
        ]
        return data


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    full_name: str | None = Field(default=None, max_length=200)
    headline: str | None = Field(default=None, max_length=300)
    current_location: str | None = Field(default=None, max_length=200)
    years_experience: float | None = Field(default=None, ge=0, le=70)
    notice_period_days: int | None = Field(default=None, ge=0, le=365)
    timezone: str = Field(default="UTC", max_length=64)
    verified_profile: VerifiedProfile = Field(default_factory=VerifiedProfile)

    @field_validator("full_name", "headline", "current_location", mode="before")
    @classmethod
    def blank_to_none(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("timezone")
    @classmethod
    def timezone_exists(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("Unknown timezone") from None
        return value


class ProfileOut(BaseModel):
    full_name: str | None
    headline: str | None
    current_location: str | None
    years_experience: float | None
    notice_period_days: int | None
    timezone: str
    verified_profile: dict
    profile_confirmed_at: datetime | None
    ai_consent: bool
    ai_consent_at: datetime | None


class ConsentUpdate(BaseModel):
    consent: bool


@router.get("", response_model=ProfileOut)
def get_profile(user_id: UUID = Depends(get_current_user_id)):
    with active_user_transaction(user_id) as conn:
        return profile_service.load_profile(conn, user_id)


@router.put("", response_model=ProfileOut)
def confirm_profile(body: ProfileUpdate, user_id: UUID = Depends(get_current_user_id)):
    """Save the profile the user has reviewed. Only this is used for matching."""
    details = body.model_dump(exclude={"verified_profile"})
    with active_user_transaction(user_id) as conn:
        return profile_service.save_profile(
            conn, user_id, details, body.verified_profile.to_document()
        )


@router.put("/ai-consent", response_model=ProfileOut)
def update_ai_consent(body: ConsentUpdate, user_id: UUID = Depends(get_current_user_id)):
    """Turn AI processing on or off. Off by default (decision DA-12)."""
    with active_user_transaction(user_id) as conn:
        return profile_service.set_ai_consent(conn, user_id, body.consent)
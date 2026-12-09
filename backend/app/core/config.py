"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Backend settings. Secrets use SecretStr so they never print in logs."""

    app_env: str = "development"
    cors_origins: str = "http://localhost:3000"

    # Database: restricted runtime role via the Supabase session pooler.
    db_host: str | None = None
    db_port: int = 5432
    db_name: str = "postgres"
    db_user: str | None = None
    jobpilot_app_db_password: SecretStr | None = None
    # Path to Supabase's CA certificate, relative to the backend folder.
    db_ssl_root_cert: str | None = None

    # Supabase Auth token verification (decision A-19).
    supabase_url: str | None = None
    supabase_jwt_issuer: str | None = None
    supabase_jwt_audience: str = "authenticated"

    # Private beta: comma-separated emails allowed in. Empty means anyone signed in.
    beta_allowed_emails: str = ""

    # AI provider: "mock" (default, offline) or "gemini".
    ai_provider: str = "mock"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    # Comma-separated models to try when the main one is busy.
    gemini_fallback_models: str = "gemini-3.1-flash-lite"

    # Job sources (decision A-12). Adzuna's country code for India is "in".
    adzuna_app_id: str | None = None
    adzuna_app_key: SecretStr | None = None
    adzuna_country: str = "in"
    jooble_api_key: SecretStr | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_configured(self) -> bool:
        """True when all runtime database settings are present."""
        return bool(self.db_host and self.db_user and self.jobpilot_app_db_password)


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
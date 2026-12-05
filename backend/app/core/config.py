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
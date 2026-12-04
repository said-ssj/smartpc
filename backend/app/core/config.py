"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    """Centralized configuration for the SmartPC backend."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="SmartPC", alias="APP_NAME")
    app_env: Literal["development", "test", "staging", "production"] = Field(
        default="development",
        alias="APP_ENV",
    )
    app_version: str = Field(default="0.1.0")

    api_host: str = Field(default="127.0.0.1", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    api_v1_prefix: str = Field(default="/api/v1")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # Optional in Phase 1: backend must boot cleanly without DB/Supabase credentials.
    database_url: str | None = Field(default=None, alias="DATABASE_URL")
    admin_database_url: str | None = Field(default=None, alias="ADMIN_DATABASE_URL")
    supabase_url: str | None = Field(default=None, alias="SUPABASE_URL")
    supabase_publishable_key: str | None = Field(default=None, alias="SUPABASE_PUBLISHABLE_KEY")
    supabase_secret_key: str | None = Field(default=None, alias="SUPABASE_SECRET_KEY")
    auth_email_redirect_url: str | None = Field(default=None, alias="AUTH_EMAIL_REDIRECT_URL")

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:4200", "http://localhost:4201"],
        alias="CORS_ORIGINS",
    )
    swipl_path: str | None = Field(default=None, alias="SWIPL_PATH")

    @field_validator(
        "database_url",
        "admin_database_url",
        "supabase_url",
        "supabase_publishable_key",
        "supabase_secret_key",
        "swipl_path",
        mode="before",
    )
    @classmethod
    def _empty_string_to_none(cls, value: str | None) -> str | None:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def is_database_configured(self) -> bool:
        return bool(self.database_url)

    @property
    def is_supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_publishable_key)

    @property
    def prolog_dir(self) -> Path:
        return PROJECT_ROOT / "prolog"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()

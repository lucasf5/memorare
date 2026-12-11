"""Runtime configuration, read from the environment (prefix ``MEMORARE_``)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from ``MEMORARE_<NAME>`` variables or a ``.env`` here or one level up."""

    model_config = SettingsConfigDict(env_prefix="MEMORARE_", env_file=("../.env", ".env"), extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./memorare.db"
    jwt_secret: str = Field(default="dev-only-secret-change-me-please-32b", min_length=32)
    jwt_ttl_minutes: int = 60 * 24 * 7
    desired_retention: float = Field(default=0.9, ge=0.7, le=0.99)
    static_dir: str | None = None
    cors_origins: list[str] = []
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Settings are read once per process."""
    return Settings()

"""Environment-backed application settings."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for the application process."""

    model_config = SettingsConfigDict(env_prefix="LIFEOS_", extra="ignore")

    app_name: str = "LifeOS"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    database_url: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Load settings once per process."""
    return Settings()

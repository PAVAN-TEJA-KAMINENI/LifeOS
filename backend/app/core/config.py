"""Environment-backed application settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for the application process."""

    model_config = SettingsConfigDict(env_prefix="LIFEOS_", extra="ignore")

    app_name: str = "LifeOS"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    database_url: str | None = None

    # Private local document storage root (must not be served publicly).
    storage_root: str = str(Path.cwd() / ".lifeos_storage")
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MiB

    # Session & CSRF cookie settings.
    session_cookie_name: str = "lifeos_session"
    csrf_cookie_name: str = "lifeos_csrf"
    session_ttl_hours: int = 24 * 7

    # Google OpenID Connect (disabled when unset).
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str | None = None

    # Due-soon window used for derived obligation due_state.
    due_soon_days: int = 7

    # Worker defaults.
    worker_poll_seconds: float = 2.0
    worker_lease_seconds: int = 120


@lru_cache
def get_settings() -> Settings:
    """Load settings once per process."""
    return Settings()

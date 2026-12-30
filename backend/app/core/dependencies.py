"""Shared FastAPI dependencies for sessions, authentication, and CSRF."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.database import (
    DatabaseConfigurationError,
    create_database_engine,
    create_session_factory,
)
from app.core.errors import AppError
from app.core.security import hash_token, tokens_equal
from app.models.auth import UserSession
from app.models.documents import User
from app.services.storage import LocalStorageAdapter, StorageAdapter

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_session_factory(request: Request) -> sessionmaker[Session]:
    """Return the configured session factory, creating it lazily on first use."""
    existing: sessionmaker[Session] | None = getattr(request.app.state, "session_factory", None)
    if existing is not None:
        return existing
    settings = get_app_settings(request)
    try:
        engine = create_database_engine(settings)
    except DatabaseConfigurationError as exc:
        raise AppError(
            "database_not_configured",
            str(exc),
            status_code=503,
        ) from None
    factory = create_session_factory(engine)
    request.app.state.db_engine = engine
    request.app.state.session_factory = factory
    return factory


def get_storage(request: Request) -> StorageAdapter:
    """Return the configured private storage adapter."""
    existing: StorageAdapter | None = getattr(request.app.state, "storage_adapter", None)
    if existing is not None:
        return existing
    settings = get_app_settings(request)
    adapter = LocalStorageAdapter(settings.storage_root)
    request.app.state.storage_adapter = adapter
    return adapter


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def get_current_user(
    request: Request,
    settings: Annotated[Settings, Depends(get_app_settings)],
    sessions: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> User:
    """Authenticate the current user from the HttpOnly session cookie."""
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise AppError("unauthenticated", "Authentication required.", status_code=401)

    if request.method in _UNSAFE_METHODS:
        csrf_cookie = request.cookies.get(settings.csrf_cookie_name)
        csrf_header = request.headers.get("X-CSRF-Token")
        if not csrf_cookie or not csrf_header or not tokens_equal(csrf_cookie, csrf_header):
            raise AppError("csrf_invalid", "Invalid or missing CSRF token.", status_code=403)

    token_digest = hash_token(raw_token)
    now = datetime.now(UTC)
    with sessions() as session:
        user_session = session.scalar(
            select(UserSession).where(
                UserSession.token_hash == token_digest,
                UserSession.revoked_at.is_(None),
            )
        )
        if user_session is None or _ensure_utc(user_session.expires_at) <= now:
            raise AppError("unauthenticated", "Session is invalid or expired.", status_code=401)
        user = session.get(User, user_session.user_id)
        if user is None or not user.is_active:
            raise AppError("unauthenticated", "Account is unavailable.", status_code=401)
        request.state.session_id = user_session.id
        return user


CurrentUser = Annotated[User, Depends(get_current_user)]
SessionFactory = Annotated[sessionmaker[Session], Depends(get_session_factory)]
AppSettings = Annotated[Settings, Depends(get_app_settings)]
StorageDep = Annotated[StorageAdapter, Depends(get_storage)]

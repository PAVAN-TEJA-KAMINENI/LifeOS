"""Authentication, backend sessions, user settings, and Google OIDC helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import generate_token, hash_password, hash_token, verify_password
from app.models.auth import OAuthAccount, OAuthState, UserSession
from app.models.documents import User, UserSettings
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    UserRead,
    UserSettingsRead,
    UserSettingsUpdate,
    UserUpdate,
)
from app.services.audit import record_audit
from app.services.database import database_transaction


@dataclass(frozen=True)
class IssuedSession:
    raw_token: str
    csrf_token: str
    expires_at: datetime
    user: UserRead


def normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if "@" not in cleaned or cleaned.startswith("@") or cleaned.endswith("@"):
        raise AppError("invalid_email", "Enter a valid email address.", status_code=422)
    local, domain = cleaned.rsplit("@", 1)
    if not local or "." not in domain:
        raise AppError("invalid_email", "Enter a valid email address.", status_code=422)
    return cleaned


def google_is_configured(settings: Settings) -> bool:
    return bool(
        settings.google_client_id and settings.google_client_secret and settings.google_redirect_uri
    )


def _to_user_read(session: Session, user: User, settings: Settings) -> UserRead:
    linked = (
        session.scalar(
            select(OAuthAccount.id).where(
                OAuthAccount.user_id == user.id, OAuthAccount.provider == "google"
            )
        )
        is not None
    )
    return UserRead(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        email_verified_at=user.email_verified_at,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
        has_google_linked=linked,
        google_oauth_enabled=google_is_configured(settings),
    )


def _create_session_row(
    session: Session,
    user: User,
    settings: Settings,
    user_agent: str | None,
    *,
    stage: dict[str, str] | None = None,
) -> IssuedSession:
    raw_token = generate_token(32)
    csrf_token = generate_token(24)
    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=settings.session_ttl_hours)
    session.add(
        UserSession(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=expires_at,
            last_seen_at=now,
            user_agent=user_agent[:255] if user_agent else None,
        )
    )
    session.flush()
    if stage is not None:
        stage["step"] = "oauth_lookup"
    return IssuedSession(
        raw_token=raw_token,
        csrf_token=csrf_token,
        expires_at=expires_at,
        user=_to_user_read(session, user, settings),
    )


def register_user(
    sessions: sessionmaker[Session],
    payload: RegisterRequest,
    settings: Settings,
    user_agent: str | None = None,
) -> IssuedSession:
    email = normalize_email(payload.email)
    with database_transaction(sessions) as session:
        existing = session.scalar(select(User.id).where(User.email == email))
        if existing is not None:
            raise AppError(
                "email_already_registered",
                "An account with this email already exists.",
                status_code=409,
            )
        user = User(
            email=email,
            display_name=payload.display_name,
            password_hash=hash_password(payload.password),
            is_active=True,
        )
        session.add(user)
        session.flush()
        session.add(
            UserSettings(
                user_id=user.id,
                timezone="Asia/Kolkata",
                locale="en-IN",
                notification_preferences={},
            )
        )
        record_audit(
            session,
            user_id=user.id,
            entity_type="user",
            entity_id=user.id,
            action="auth.register",
        )
        return _create_session_row(session, user, settings, user_agent)


def login_user(
    sessions: sessionmaker[Session],
    payload: LoginRequest,
    settings: Settings,
    user_agent: str | None = None,
) -> IssuedSession:
    email = normalize_email(payload.email)
    stage: dict[str, str] = {"step": "user_lookup"}
    with database_transaction(sessions, operation="auth.login", stage=stage) as session:
        user = session.scalar(select(User).where(User.email == email))
        stage["step"] = "password_verify"
        if (
            user is None
            or not user.is_active
            or not user.password_hash
            or not verify_password(payload.password, user.password_hash)
        ):
            raise AppError(
                "invalid_credentials",
                "Email or password is incorrect.",
                status_code=401,
            )
        stage["step"] = "audit_insert"
        record_audit(
            session,
            user_id=user.id,
            entity_type="user",
            entity_id=user.id,
            action="auth.login",
        )
        session.flush()
        stage["step"] = "session_insert"
        issued = _create_session_row(session, user, settings, user_agent, stage=stage)
        stage["step"] = "commit"
        return issued


def logout_session(
    sessions: sessionmaker[Session],
    *,
    session_id: UUID,
    user_id: UUID,
) -> None:
    now = datetime.now(UTC)
    with database_transaction(sessions) as session:
        user_session = session.get(UserSession, session_id)
        if user_session is not None and user_session.user_id == user_id:
            user_session.revoked_at = now
        record_audit(
            session,
            user_id=user_id,
            entity_type="user_session",
            entity_id=session_id,
            action="auth.logout",
        )


def get_user_profile(
    sessions: sessionmaker[Session], user_id: UUID, settings: Settings
) -> UserRead:
    with database_transaction(sessions) as session:
        user = session.get(User, user_id)
        if user is None:
            raise AppError("not_found", "User not found.", status_code=404)
        return _to_user_read(session, user, settings)


def update_user_profile(
    sessions: sessionmaker[Session],
    user_id: UUID,
    payload: UserUpdate,
    settings: Settings,
) -> UserRead:
    with database_transaction(sessions) as session:
        user = session.get(User, user_id)
        if user is None:
            raise AppError("not_found", "User not found.", status_code=404)
        if "display_name" in payload.model_fields_set:
            user.display_name = payload.display_name
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="user",
            entity_id=user_id,
            action="user.updated",
        )
        return _to_user_read(session, user, settings)


def get_user_settings(sessions: sessionmaker[Session], user_id: UUID) -> UserSettingsRead:
    with database_transaction(sessions) as session:
        settings_row = session.get(UserSettings, user_id)
        if settings_row is None:
            settings_row = UserSettings(
                user_id=user_id,
                timezone="Asia/Kolkata",
                locale="en-IN",
                notification_preferences={},
            )
            session.add(settings_row)
            session.flush()
        return UserSettingsRead.model_validate(settings_row)


def update_user_settings(
    sessions: sessionmaker[Session], user_id: UUID, payload: UserSettingsUpdate
) -> UserSettingsRead:
    with database_transaction(sessions) as session:
        settings_row = session.get(UserSettings, user_id)
        if settings_row is None:
            settings_row = UserSettings(
                user_id=user_id,
                timezone="Asia/Kolkata",
                locale="en-IN",
                notification_preferences={},
            )
            session.add(settings_row)
        if "timezone" in payload.model_fields_set and payload.timezone is not None:
            try:
                ZoneInfo(payload.timezone)
            except ZoneInfoNotFoundError as exc:
                raise AppError(
                    "invalid_timezone",
                    f"Unknown IANA timezone '{payload.timezone}'.",
                    status_code=422,
                ) from exc
            settings_row.timezone = payload.timezone
        if "locale" in payload.model_fields_set and payload.locale is not None:
            settings_row.locale = payload.locale
        if (
            "notification_preferences" in payload.model_fields_set
            and payload.notification_preferences is not None
        ):
            settings_row.notification_preferences = payload.notification_preferences
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="user_settings",
            entity_id=user_id,
            action="user_settings.updated",
        )
        return UserSettingsRead.model_validate(settings_row)


def start_google_oidc(
    sessions: sessionmaker[Session],
    settings: Settings,
    *,
    flow: str = "login",
    user_id: UUID | None = None,
) -> tuple[str, str]:
    """Create a durable OAuth state/nonce and build the minimal-scope Google OIDC URL."""
    if not google_is_configured(settings):
        raise AppError(
            "google_oauth_not_configured",
            "Google sign-in is not configured in this environment.",
            status_code=503,
        )
    raw_state = generate_token(24)
    nonce = generate_token(24)
    expires_at = datetime.now(UTC) + timedelta(minutes=10)
    with database_transaction(sessions) as session:
        session.add(
            OAuthState(
                state_hash=hash_token(raw_state),
                nonce=nonce,
                flow=flow,
                user_id=user_id,
                expires_at=expires_at,
            )
        )
    params = {
        "client_id": settings.google_client_id or "",
        "redirect_uri": settings.google_redirect_uri or "",
        "response_type": "code",
        "scope": "openid email profile",
        "state": raw_state,
        "nonce": nonce,
    }
    return f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}", raw_state


def unlink_google_account(sessions: sessionmaker[Session], user_id: UUID) -> None:
    """Unlink Google only if the user still has a password login method."""
    with database_transaction(sessions) as session:
        user = session.get(User, user_id)
        if user is None:
            raise AppError("not_found", "User not found.", status_code=404)
        account = session.scalar(
            select(OAuthAccount).where(
                OAuthAccount.user_id == user_id, OAuthAccount.provider == "google"
            )
        )
        if account is None:
            raise AppError("not_found", "No linked Google account found.", status_code=404)
        if not user.password_hash:
            raise AppError(
                "cannot_unlink_last_login",
                "Cannot unlink Google without another login method configured.",
                status_code=409,
            )
        session.delete(account)
        record_audit(
            session,
            user_id=user_id,
            entity_type="oauth_account",
            entity_id=account.id,
            action="auth.google_unlinked",
        )

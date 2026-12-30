"""Authentication endpoints under /api/v1/auth."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from app.core.dependencies import AppSettings, CurrentUser, SessionFactory
from app.core.errors import AppError
from app.schemas.auth import (
    GoogleStartResponse,
    LoginRequest,
    RegisterRequest,
    UserRead,
)
from app.schemas.common import MessageResponse
from app.services.auth import (
    IssuedSession,
    get_user_profile,
    login_user,
    logout_session,
    register_user,
    start_google_oidc,
    unlink_google_account,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _set_auth_cookies(response: Response, issued: IssuedSession, settings: AppSettings) -> None:
    secure = settings.environment == "production"
    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(
        key=settings.session_cookie_name,
        value=issued.raw_token,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=issued.csrf_token,
        httponly=False,
        secure=secure,
        samesite="lax",
        max_age=max_age,
        path="/",
    )


def _clear_auth_cookies(response: Response, settings: AppSettings) -> None:
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    response.delete_cookie(key=settings.csrf_cookie_name, path="/")


@router.post("/register", response_model=UserRead, status_code=201)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    sessions: SessionFactory,
    settings: AppSettings,
) -> UserRead:
    issued = register_user(sessions, payload, settings, request.headers.get("user-agent"))
    _set_auth_cookies(response, issued, settings)
    return issued.user


@router.post("/login", response_model=UserRead)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    sessions: SessionFactory,
    settings: AppSettings,
) -> UserRead:
    issued = login_user(sessions, payload, settings, request.headers.get("user-agent"))
    _set_auth_cookies(response, issued, settings)
    return issued.user


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> Response:
    session_id = request.state.session_id
    logout_session(sessions, session_id=session_id, user_id=current_user.id)
    _clear_auth_cookies(response, settings)
    response.status_code = 204
    return response


@router.get("/me", response_model=UserRead)
def me(
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> UserRead:
    return get_user_profile(sessions, current_user.id, settings)


@router.get("/google/start", response_model=GoogleStartResponse)
def google_start(sessions: SessionFactory, settings: AppSettings) -> GoogleStartResponse:
    url, state = start_google_oidc(sessions, settings, flow="login")
    return GoogleStartResponse(authorization_url=url, state=state)


@router.get("/google/callback")
def google_callback(settings: AppSettings) -> None:
    if not (
        settings.google_client_id and settings.google_client_secret and settings.google_redirect_uri
    ):
        raise AppError(
            "google_oauth_not_configured",
            "Google sign-in is not configured in this environment.",
            status_code=503,
        )
    raise AppError(
        "google_oauth_exchange_unavailable",
        "External OIDC token exchange requires owner-approved Google credentials and verification.",
        status_code=501,
    )


@router.post("/google/link/start", response_model=GoogleStartResponse)
def google_link_start(
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> GoogleStartResponse:
    url, state = start_google_oidc(sessions, settings, flow="link", user_id=current_user.id)
    return GoogleStartResponse(authorization_url=url, state=state)


@router.post("/google/unlink", response_model=MessageResponse)
def google_unlink(current_user: CurrentUser, sessions: SessionFactory) -> MessageResponse:
    unlink_google_account(sessions, current_user.id)
    return MessageResponse(message="Google account unlinked.")

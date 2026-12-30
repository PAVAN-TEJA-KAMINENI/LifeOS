"""User profile and settings endpoints under /api/v1/users."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.dependencies import AppSettings, CurrentUser, SessionFactory
from app.schemas.auth import UserRead, UserSettingsRead, UserSettingsUpdate, UserUpdate
from app.services.auth import (
    get_user_profile,
    get_user_settings,
    update_user_profile,
    update_user_settings,
)

router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.get("/me", response_model=UserRead)
def read_me(
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> UserRead:
    return get_user_profile(sessions, current_user.id, settings)


@router.patch("/me", response_model=UserRead)
def patch_me(
    payload: UserUpdate,
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> UserRead:
    return update_user_profile(sessions, current_user.id, payload, settings)


@router.get("/me/settings", response_model=UserSettingsRead)
def read_settings(current_user: CurrentUser, sessions: SessionFactory) -> UserSettingsRead:
    return get_user_settings(sessions, current_user.id)


@router.patch("/me/settings", response_model=UserSettingsRead)
def patch_settings(
    payload: UserSettingsUpdate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> UserSettingsRead:
    return update_user_settings(sessions, current_user.id, payload)

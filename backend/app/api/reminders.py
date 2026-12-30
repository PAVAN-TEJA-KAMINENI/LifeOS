"""Reminder and notification endpoints under /api/v1."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.core.dependencies import CurrentUser, SessionFactory
from app.schemas.common import PageResponse
from app.schemas.reminders import NotificationRead, ReminderCreate, ReminderRead
from app.services.reminders import (
    cancel_reminder,
    list_notifications,
    list_reminders,
    mark_notification_read,
    schedule_reminder,
)

router = APIRouter(prefix="/api/v1", tags=["reminders"])


@router.get("/reminders", response_model=list[ReminderRead])
def get_reminders(
    current_user: CurrentUser,
    sessions: SessionFactory,
    obligation_id: UUID | None = None,
) -> list[ReminderRead]:
    return list_reminders(sessions, user_id=current_user.id, obligation_id=obligation_id)


@router.post("/obligations/{obligation_id}/reminders", response_model=ReminderRead, status_code=201)
def post_reminder(
    obligation_id: UUID,
    payload: ReminderCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ReminderRead:
    return schedule_reminder(
        sessions,
        user_id=current_user.id,
        obligation_id=obligation_id,
        payload=payload,
    )


@router.delete("/reminders/{reminder_id}", status_code=204)
def delete_reminder(
    reminder_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> Response:
    cancel_reminder(sessions, user_id=current_user.id, reminder_id=reminder_id)
    return Response(status_code=204)


@router.get("/notifications", response_model=PageResponse[NotificationRead])
def get_notifications(
    current_user: CurrentUser,
    sessions: SessionFactory,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    unread_only: bool = False,
) -> PageResponse[NotificationRead]:
    items, total = list_notifications(
        sessions,
        user_id=current_user.id,
        offset=offset,
        limit=limit,
        unread_only=unread_only,
    )
    return PageResponse(items=items, total=total, offset=offset, limit=limit)


@router.post("/notifications/{notification_id}/read", response_model=NotificationRead)
def post_mark_read(
    notification_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> NotificationRead:
    return mark_notification_read(
        sessions, user_id=current_user.id, notification_id=notification_id
    )

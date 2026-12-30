"""Reminder scheduling and in-app notification delivery service."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.models.obligations import Obligation
from app.models.operations import Notification, NotificationAttempt, Reminder
from app.schemas.reminders import NotificationRead, ReminderCreate, ReminderRead
from app.services.audit import record_audit
from app.services.database import database_transaction
from app.services.jobs import enqueue_job


def _reminder_dedupe_key(obligation_id: UUID, scheduled_at: datetime, channel: str) -> str:
    ts = scheduled_at.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"reminder:{obligation_id}:{channel}:{ts}"


def schedule_reminder(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    obligation_id: UUID,
    payload: ReminderCreate,
) -> ReminderRead:
    if payload.channel != "in_app":
        raise AppError(
            "channel_outside_p0",
            "External email delivery is deferred outside P0. Use 'in_app'.",
            status_code=422,
        )
    scheduled_utc = (
        payload.scheduled_at.replace(tzinfo=UTC)
        if payload.scheduled_at.tzinfo is None
        else payload.scheduled_at.astimezone(UTC)
    )
    dedupe_key = _reminder_dedupe_key(obligation_id, scheduled_utc, payload.channel)
    with database_transaction(sessions) as session:
        obligation = session.scalar(
            select(Obligation).where(Obligation.id == obligation_id, Obligation.user_id == user_id)
        )
        if obligation is None:
            raise AppError("not_found", "Obligation not found.", status_code=404)
        existing = session.scalar(select(Reminder).where(Reminder.dedupe_key == dedupe_key))
        if existing is not None:
            if existing.user_id != user_id:
                raise AppError("conflict", "Reminder key conflict.", status_code=409)
            return ReminderRead.model_validate(existing)
        reminder = Reminder(
            user_id=user_id,
            obligation_id=obligation_id,
            scheduled_at=scheduled_utc,
            channel=payload.channel,
            status="scheduled",
            dedupe_key=dedupe_key,
        )
        session.add(reminder)
        session.flush()
        enqueue_job(
            session,
            job_type="dispatch_reminder",
            user_id=user_id,
            payload={"reminder_id": str(reminder.id)},
            dedupe_key=f"job:{dedupe_key}",
            available_at=scheduled_utc,
        )
        record_audit(
            session,
            user_id=user_id,
            entity_type="reminder",
            entity_id=reminder.id,
            action="reminder.scheduled",
            metadata={"obligation_id": str(obligation_id), "channel": reminder.channel},
        )
        return ReminderRead.model_validate(reminder)


def list_reminders(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    obligation_id: UUID | None = None,
) -> list[ReminderRead]:
    filters = [Reminder.user_id == user_id]
    if obligation_id is not None:
        filters.append(Reminder.obligation_id == obligation_id)
    with database_transaction(sessions) as session:
        rows = list(
            session.scalars(select(Reminder).where(*filters).order_by(Reminder.scheduled_at.asc()))
        )
        return [ReminderRead.model_validate(r) for r in rows]


def cancel_reminder(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    reminder_id: UUID,
) -> None:
    with database_transaction(sessions) as session:
        reminder = session.scalar(
            select(Reminder).where(Reminder.id == reminder_id, Reminder.user_id == user_id)
        )
        if reminder is None:
            raise AppError("not_found", "Reminder not found.", status_code=404)
        reminder.status = "cancelled"
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="reminder",
            entity_id=reminder.id,
            action="reminder.cancelled",
        )


def dispatch_reminder_job(session: Session, *, reminder_id: UUID) -> None:
    """Deliver a scheduled in-app reminder idempotently inside the worker transaction."""
    reminder = session.get(Reminder, reminder_id)
    if reminder is None or reminder.status in {"sent", "cancelled"}:
        return
    obligation = session.get(Obligation, reminder.obligation_id)
    if obligation is None or obligation.status in {"cancelled", "superseded"}:
        reminder.status = "cancelled"
        session.flush()
        return

    now = datetime.now(UTC)
    existing_notification = session.scalar(
        select(Notification).where(Notification.reminder_id == reminder.id)
    )
    if existing_notification is None:
        session.add(
            Notification(
                user_id=reminder.user_id,
                reminder_id=reminder.id,
                notification_type="obligation_reminder",
                title=f"Reminder: {obligation.title}",
                body=(
                    f"Due {obligation.due_date.isoformat()}."
                    if obligation.due_date
                    else "Upcoming obligation reminder."
                ),
                payload={"obligation_id": str(obligation.id)},
            )
        )
    session.add(
        NotificationAttempt(
            user_id=reminder.user_id,
            reminder_id=reminder.id,
            channel=reminder.channel,
            attempted_at=now,
            result="success",
        )
    )
    reminder.status = "sent"
    reminder.sent_at = now
    session.flush()


def list_notifications(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    offset: int = 0,
    limit: int = 25,
    unread_only: bool = False,
) -> tuple[list[NotificationRead], int]:
    filters = [Notification.user_id == user_id]
    if unread_only:
        filters.append(Notification.read_at.is_(None))
    with database_transaction(sessions) as session:
        total = int(
            session.scalar(select(func.count()).select_from(Notification).where(*filters)) or 0
        )
        rows = list(
            session.scalars(
                select(Notification)
                .where(*filters)
                .order_by(Notification.created_at.desc(), Notification.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return [NotificationRead.model_validate(r) for r in rows], total


def mark_notification_read(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    notification_id: UUID,
) -> NotificationRead:
    with database_transaction(sessions) as session:
        notification = session.scalar(
            select(Notification).where(
                Notification.id == notification_id, Notification.user_id == user_id
            )
        )
        if notification is None:
            raise AppError("not_found", "Notification not found.", status_code=404)
        if notification.read_at is None:
            notification.read_at = datetime.now(UTC)
        session.flush()
        return NotificationRead.model_validate(notification)

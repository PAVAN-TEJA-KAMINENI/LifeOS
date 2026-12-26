"""Evidence, reminders, and operational records."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, Identified, Owned, Timestamps


class Evidence(Identified, Owned, Base):
    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint("(action_id IS NULL) <> (obligation_id IS NULL)", name="one_target"),
        CheckConstraint(
            "(evidence_type = 'document_file' AND document_file_id IS NOT NULL "
            "AND storage_key IS NULL) OR "
            "(evidence_type = 'uploaded' AND document_file_id IS NULL "
            "AND storage_key IS NOT NULL AND length(btrim(storage_key)) > 0) OR "
            "(evidence_type = 'text' AND document_file_id IS NULL AND storage_key IS NULL "
            "AND note IS NOT NULL AND length(btrim(note)) > 0)",
            name="representation",
        ),
    )

    action_id: Mapped[UUID | None] = mapped_column(ForeignKey("actions.id"))
    obligation_id: Mapped[UUID | None] = mapped_column(ForeignKey("obligations.id"))
    document_file_id: Mapped[UUID | None] = mapped_column(ForeignKey("document_files.id"))
    storage_key: Mapped[str | None] = mapped_column(String(512))
    evidence_type: Mapped[str] = mapped_column(String(32))
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class Verification(Identified, Owned, Base):
    __tablename__ = "verifications"
    __table_args__ = (
        CheckConstraint("(action_id IS NULL) <> (obligation_id IS NULL)", name="one_target"),
        CheckConstraint("status IN ('approved','rejected','needs_more_info')", name="status"),
    )

    action_id: Mapped[UUID | None] = mapped_column(ForeignKey("actions.id"))
    obligation_id: Mapped[UUID | None] = mapped_column(ForeignKey("obligations.id"))
    evidence_id: Mapped[UUID | None] = mapped_column(ForeignKey("evidence.id"))
    status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class Reminder(Identified, Owned, Timestamps, Base):
    __tablename__ = "reminders"
    __table_args__ = (
        CheckConstraint("channel IN ('in_app','email')", name="channel"),
        CheckConstraint(
            "status IN ('scheduled','processing','sent','failed','cancelled')", name="status"
        ),
        Index("ix_reminders_status_scheduled", "status", "scheduled_at"),
        Index("ix_reminders_user_scheduled", "user_id", "scheduled_at"),
    )

    obligation_id: Mapped[UUID] = mapped_column(ForeignKey("obligations.id"))
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    channel: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="scheduled")
    dedupe_key: Mapped[str] = mapped_column(String(255), unique=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Notification(Identified, Owned, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read_created", "user_id", "read_at", "created_at"),
    )

    reminder_id: Mapped[UUID | None] = mapped_column(ForeignKey("reminders.id"))
    notification_type: Mapped[str] = mapped_column(String(48))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )


class NotificationAttempt(Identified, Owned, Base):
    __tablename__ = "notification_attempts"
    __table_args__ = (
        CheckConstraint(
            "result IN ('success','retryable_failure','permanent_failure')", name="result"
        ),
    )

    reminder_id: Mapped[UUID] = mapped_column(ForeignKey("reminders.id"))
    channel: Mapped[str] = mapped_column(String(20))
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    result: Mapped[str] = mapped_column(String(20))
    provider_message_id: Mapped[str | None] = mapped_column(String(255))
    error_code: Mapped[str | None] = mapped_column(String(100))


class BackgroundJob(Identified, Timestamps, Base):
    __tablename__ = "background_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued','running','succeeded','failed','cancelled')", name="status"
        ),
        Index("ix_background_jobs_available", "status", "available_at", "priority"),
        Index("ix_background_jobs_lease", "lease_expires_at"),
        CheckConstraint("attempts >= 0 AND max_attempts > 0", name="attempts"),
    )

    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    job_type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    priority: Mapped[int] = mapped_column(SmallInteger, default=0)
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    attempts: Mapped[int] = mapped_column(default=0)
    max_attempts: Mapped[int]
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by: Mapped[str | None] = mapped_column(String(100))
    dedupe_key: Mapped[str | None] = mapped_column(String(255), unique=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


class AuditLog(Identified, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_user_occurred", "user_id", "occurred_at"),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )

    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[UUID | None]
    action: Mapped[str] = mapped_column(String(64))
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, server_default=text("'{}'::jsonb")
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )

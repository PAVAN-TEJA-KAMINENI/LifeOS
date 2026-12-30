"""Reminder and in-app notification schemas."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

ReminderChannel = Literal["in_app", "email"]
ReminderStatus = Literal["scheduled", "processing", "sent", "failed", "cancelled"]


class ReminderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scheduled_at: datetime
    channel: ReminderChannel = "in_app"


class ReminderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    obligation_id: UUID
    scheduled_at: datetime
    channel: ReminderChannel
    status: ReminderStatus
    dedupe_key: str
    sent_at: datetime | None
    created_at: datetime
    updated_at: datetime


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    reminder_id: UUID | None
    notification_type: str
    title: str
    body: str
    payload: dict[str, Any]
    read_at: datetime | None
    created_at: datetime

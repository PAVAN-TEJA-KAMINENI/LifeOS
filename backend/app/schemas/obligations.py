"""Obligation, suggestion, and recurring schedule schemas."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ObligationTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)
]
ObligationType = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
]
ObligationStatus = Literal["proposed", "active", "cancelled", "superseded"]
ProgressStatus = Literal["open", "in_progress", "awaiting_verification", "verified"]
SourceType = Literal["manual", "document", "recurring"]
SuggestionStatus = Literal["pending", "accepted", "rejected", "dismissed"]
ScheduleFrequency = Literal["daily", "weekly", "monthly", "quarterly", "yearly", "custom"]
SupportedFrequency = Literal["daily", "weekly", "monthly", "quarterly", "yearly"]
DueState = Literal[
    "none", "upcoming", "due_soon", "overdue", "completed", "cancelled", "superseded"
]


class ObligationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ObligationTitle
    obligation_type: ObligationType = "general"
    description: str | None = None
    asset_id: UUID | None = None
    due_date: date | None = None
    amount: Decimal | None = Field(default=None, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    status: Literal["proposed", "active"] = "active"
    document_ids: list[UUID] = Field(default_factory=list)


class ObligationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ObligationTitle | None = None
    obligation_type: ObligationType | None = None
    description: str | None = None
    asset_id: UUID | None = None
    due_date: date | None = None
    amount: Decimal | None = Field(default=None, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    progress_status: ProgressStatus | None = None


class ObligationSupersedeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ObligationTitle | None = None
    description: str | None = None
    obligation_type: ObligationType | None = None
    due_date: date | None = None
    amount: Decimal | None = Field(default=None, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)


class ObligationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    asset_id: UUID | None
    schedule_id: UUID | None
    title: str
    description: str | None
    obligation_type: str
    status: ObligationStatus
    progress_status: ProgressStatus
    occurrence_date: date | None
    due_date: date | None
    due_state: DueState = "none"
    amount: Decimal | None
    currency: str | None
    source_type: SourceType
    confidence: Decimal | None
    completed_at: datetime | None
    supersedes_obligation_id: UUID | None
    created_at: datetime
    updated_at: datetime


class ObligationSuggestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    extraction_run_id: UUID | None
    title: str
    obligation_type: str
    candidate_due_date: date | None
    candidate_amount: Decimal | None
    currency: str | None
    confidence: Decimal | None
    reason: str | None
    source_reference: dict[str, Any] | None
    status: SuggestionStatus
    resolved_obligation_id: UUID | None
    reviewed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SuggestionAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ObligationTitle | None = None
    obligation_type: ObligationType | None = None
    due_date: date | None = None
    amount: Decimal | None = Field(default=None, max_digits=14, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    asset_id: UUID | None = None


class ObligationScheduleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ObligationTitle
    frequency: SupportedFrequency
    interval_count: int = Field(default=1, ge=1)
    anchor_date: date
    end_date: date | None = None
    timezone: str = Field(default="Asia/Kolkata", min_length=1, max_length=64)
    obligation_type: ObligationType = "recurring"
    is_active: bool = True


class ObligationScheduleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ObligationTitle | None = None
    end_date: date | None = None
    is_active: bool | None = None


class ObligationScheduleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    frequency: ScheduleFrequency
    interval_count: int
    anchor_date: date
    next_due_date: date
    end_date: date | None
    timezone: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ScheduleGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    until_date: date
    obligation_type: ObligationType = "recurring"


class ScheduleGenerateResponse(BaseModel):
    schedule_id: UUID
    created_count: int
    created_ids: list[UUID]
    next_due_date: date

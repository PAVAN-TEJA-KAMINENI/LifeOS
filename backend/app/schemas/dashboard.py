"""Dashboard summary, activity history, and baseline search schemas."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UpcomingResponsibility(BaseModel):
    id: UUID
    title: str
    due_date: date
    amount: Decimal | None
    currency: str | None


class DashboardSummaryRead(BaseModel):
    documents_total: int
    documents_needs_review: int
    pending_suggestions: int
    obligations_active: int
    obligations_due_soon: int
    obligations_overdue: int
    obligations_verified: int
    assets_total: int
    actions_open: int
    notifications_unread: int
    upcoming: list[UpcomingResponsibility] = Field(default_factory=list)


class ActivityItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity_type: str
    entity_id: UUID | None
    action: str
    metadata: dict[str, Any]
    occurred_at: datetime


class SearchResultItem(BaseModel):
    kind: Literal["document", "asset", "obligation", "action"]
    id: UUID
    title: str
    subtitle: str | None = None
    status: str
    path: str


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResultItem]

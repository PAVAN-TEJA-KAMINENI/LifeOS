"""Action and action dependency schemas."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ActionTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
ActionStatus = Literal["todo", "in_progress", "completed", "skipped", "cancelled"]


class ActionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ActionTitle
    description: str | None = None
    due_date: date | None = None
    position: int | None = Field(default=None, ge=0)


class ActionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: ActionTitle | None = None
    description: str | None = None
    status: ActionStatus | None = None
    due_date: date | None = None
    position: int | None = Field(default=None, ge=0)


class ActionDependencyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    depends_on_action_id: UUID


class ActionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    obligation_id: UUID
    title: str
    description: str | None
    status: ActionStatus
    due_date: date | None
    position: int
    completed_at: datetime | None
    depends_on_ids: list[UUID] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

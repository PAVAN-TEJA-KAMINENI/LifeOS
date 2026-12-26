"""Assets, obligations, schedules, and action records."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Identified, Owned, Timestamps


class Asset(Identified, Owned, Timestamps, Base):
    __tablename__ = "assets"
    __table_args__ = (Index("ix_assets_user_type_status", "user_id", "asset_type", "status"),)

    name: Mapped[str] = mapped_column(String(200))
    asset_type: Mapped[str] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(Text)
    attributes: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    status: Mapped[str] = mapped_column(String(20), default="active")
    documents: Mapped[list[AssetDocument]] = relationship(back_populates="asset")


class AssetDocument(Base):
    __tablename__ = "asset_documents"
    __table_args__ = (Index("ix_asset_documents_document", "document_id"),)

    asset_id: Mapped[UUID] = mapped_column(ForeignKey("assets.id"), primary_key=True)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    relationship_type: Mapped[str] = mapped_column(String(48))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )

    asset: Mapped[Asset] = relationship(back_populates="documents")


class ObligationSchedule(Identified, Owned, Timestamps, Base):
    __tablename__ = "obligation_schedules"
    __table_args__ = (
        CheckConstraint("interval_count > 0", name="interval_positive"),
        CheckConstraint(
            "frequency IN ('daily','weekly','monthly','quarterly','yearly','custom')",
            name="frequency",
        ),
    )

    title: Mapped[str] = mapped_column(String(240))
    frequency: Mapped[str] = mapped_column(String(16))
    interval_count: Mapped[int]
    anchor_date: Mapped[date]
    next_due_date: Mapped[date]
    end_date: Mapped[date | None]
    timezone: Mapped[str] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(default=True)
    obligations: Mapped[list[Obligation]] = relationship(back_populates="schedule")


class Obligation(Identified, Owned, Timestamps, Base):
    __tablename__ = "obligations"
    __table_args__ = (
        CheckConstraint(
            "(schedule_id IS NULL) = (occurrence_date IS NULL)", name="occurrence_schedule_pair"
        ),
        Index(
            "uq_obligations_current_occurrence",
            "schedule_id",
            "occurrence_date",
            unique=True,
            postgresql_where=text(
                "schedule_id IS NOT NULL AND occurrence_date IS NOT NULL AND status <> 'superseded'"
            ),
        ),
        CheckConstraint("status IN ('proposed','active','cancelled','superseded')", name="status"),
        CheckConstraint(
            "progress_status IN ('open','in_progress','awaiting_verification','verified')",
            name="progress",
        ),
        CheckConstraint("source_type IN ('manual','document','recurring')", name="source"),
        CheckConstraint("confidence IS NULL OR confidence BETWEEN 0 AND 1", name="confidence"),
        Index("ix_obligations_user_status_due", "user_id", "status", "due_date"),
        Index("ix_obligations_user_progress_due", "user_id", "progress_status", "due_date"),
    )

    asset_id: Mapped[UUID | None] = mapped_column(ForeignKey("assets.id"))
    schedule_id: Mapped[UUID | None] = mapped_column(ForeignKey("obligation_schedules.id"))
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str | None] = mapped_column(Text)
    obligation_type: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="proposed")
    progress_status: Mapped[str] = mapped_column(String(24), default="open")
    occurrence_date: Mapped[date | None]
    due_date: Mapped[date | None]
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str | None] = mapped_column(String(3))
    source_type: Mapped[str] = mapped_column(String(20))
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    supersedes_obligation_id: Mapped[UUID | None] = mapped_column(ForeignKey("obligations.id"))
    schedule: Mapped[ObligationSchedule | None] = relationship(back_populates="obligations")
    actions: Mapped[list[Action]] = relationship(back_populates="obligation")
    documents: Mapped[list[ObligationDocument]] = relationship(back_populates="obligation")


class ObligationDocument(Base):
    __tablename__ = "obligation_documents"
    __table_args__ = (Index("ix_obligation_documents_document", "document_id"),)

    obligation_id: Mapped[UUID] = mapped_column(ForeignKey("obligations.id"), primary_key=True)
    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    relationship_type: Mapped[str] = mapped_column(String(48))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )

    obligation: Mapped[Obligation] = relationship(back_populates="documents")


class ObligationSuggestion(Identified, Owned, Timestamps, Base):
    __tablename__ = "obligation_suggestions"
    __table_args__ = (
        CheckConstraint("status IN ('pending','accepted','rejected','dismissed')", name="status"),
        CheckConstraint("confidence IS NULL OR confidence BETWEEN 0 AND 1", name="confidence"),
        Index("ix_obligation_suggestions_user_status", "user_id", "status"),
    )

    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id"))
    extraction_run_id: Mapped[UUID | None] = mapped_column(ForeignKey("extraction_runs.id"))
    title: Mapped[str] = mapped_column(String(240))
    obligation_type: Mapped[str] = mapped_column(String(64))
    candidate_due_date: Mapped[date | None]
    candidate_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    currency: Mapped[str | None] = mapped_column(String(3))
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    reason: Mapped[str | None] = mapped_column(Text)
    source_reference: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    resolved_obligation_id: Mapped[UUID | None] = mapped_column(ForeignKey("obligations.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Action(Identified, Owned, Timestamps, Base):
    __tablename__ = "actions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('todo','in_progress','completed','skipped','cancelled')", name="status"
        ),
        Index("ix_actions_obligation_position", "obligation_id", "position"),
        Index("ix_actions_user_status_due", "user_id", "status", "due_date"),
    )

    obligation_id: Mapped[UUID] = mapped_column(ForeignKey("obligations.id"))
    title: Mapped[str] = mapped_column(String(240))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="todo")
    due_date: Mapped[date | None]
    position: Mapped[int] = mapped_column(default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    obligation: Mapped[Obligation] = relationship(back_populates="actions")


class ActionDependency(Base):
    __tablename__ = "action_dependencies"
    __table_args__ = (CheckConstraint("action_id <> depends_on_action_id", name="not_self"),)

    action_id: Mapped[UUID] = mapped_column(ForeignKey("actions.id"), primary_key=True)
    depends_on_action_id: Mapped[UUID] = mapped_column(ForeignKey("actions.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )

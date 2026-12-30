"""User profiles, documents, and extraction records."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, Identified, Owned, Timestamps


class User(Identified, Timestamps, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True)
    display_name: Mapped[str | None] = mapped_column(String(160))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(default=True)


class UserSettings(Timestamps, Base):
    __tablename__ = "user_settings"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    timezone: Mapped[str] = mapped_column(String(64), server_default="Asia/Kolkata")
    locale: Mapped[str] = mapped_column(String(16), server_default="en-IN")
    notification_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )


class Document(Identified, Owned, Timestamps, Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('uploaded','processing','ready','needs_review','failed','archived')",
            name="status",
        ),
        Index("ix_documents_user_status", "user_id", "status"),
        Index("ix_documents_user_created", "user_id", "created_at"),
    )

    title: Mapped[str] = mapped_column(String(240))
    document_type: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(24), default="uploaded")
    notes: Mapped[str | None] = mapped_column(Text)
    files: Mapped[list[DocumentFile]] = relationship(back_populates="document")
    extraction_runs: Mapped[list[ExtractionRun]] = relationship(
        back_populates="document", foreign_keys="ExtractionRun.document_id"
    )


class DocumentFile(Identified, Owned, Base):
    __tablename__ = "document_files"
    __table_args__ = (
        UniqueConstraint("document_id", "version_number"),
        UniqueConstraint("document_id", "id", name="uq_document_files_document_id_id"),
        CheckConstraint("version_number > 0", name="version_positive"),
        CheckConstraint("size_bytes > 0", name="size_positive"),
        Index(
            "uq_document_files_current",
            "document_id",
            unique=True,
            postgresql_where=text("is_current"),
        ),
    )

    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id"), index=True)
    version_number: Mapped[int]
    storage_key: Mapped[str] = mapped_column(String(512), unique=True)
    original_filename: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(127))
    size_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    is_current: Mapped[bool] = mapped_column(default=False)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    document: Mapped[Document] = relationship(back_populates="files")


class ExtractionRun(Identified, Owned, Base):
    __tablename__ = "extraction_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued','processing','completed','needs_review','failed')", name="status"
        ),
        Index("ix_extraction_runs_document_created", "document_id", "created_at"),
        ForeignKeyConstraint(
            ["document_id", "source_document_file_id"],
            ["document_files.document_id", "document_files.id"],
            name="fk_extraction_runs_source_document_file",
        ),
    )

    document_id: Mapped[UUID] = mapped_column(ForeignKey("documents.id"))
    status: Mapped[str] = mapped_column(String(24), default="queued")
    source_document_file_id: Mapped[UUID | None] = mapped_column(index=True)
    extractor_version: Mapped[str] = mapped_column(String(80))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(80))
    error_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    document: Mapped[Document] = relationship(
        back_populates="extraction_runs", foreign_keys=[document_id]
    )
    fields: Mapped[list[ExtractedField]] = relationship(back_populates="run")


class ExtractedField(Identified, Owned, Timestamps, Base):
    __tablename__ = "extracted_fields"
    __table_args__ = (
        UniqueConstraint("extraction_run_id", "field_key", "ordinal"),
        CheckConstraint("confidence IS NULL OR confidence BETWEEN 0 AND 1", name="confidence"),
        CheckConstraint(
            "review_status IN ('unreviewed','accepted','corrected','rejected')",
            name="review_status",
        ),
    )

    extraction_run_id: Mapped[UUID] = mapped_column(ForeignKey("extraction_runs.id"), index=True)
    field_key: Mapped[str] = mapped_column(String(100))
    ordinal: Mapped[int] = mapped_column(default=0)
    raw_value: Mapped[str | None] = mapped_column(Text)
    normalized_value: Mapped[Any | None] = mapped_column(JSONB)
    user_value: Mapped[Any | None] = mapped_column(JSONB)
    value_type: Mapped[str] = mapped_column(String(24))
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    source_reference: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    review_status: Mapped[str] = mapped_column(String(20), default="unreviewed")
    run: Mapped[ExtractionRun] = relationship(back_populates="fields")

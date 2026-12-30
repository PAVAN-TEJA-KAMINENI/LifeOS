"""Extraction run and extracted field review schemas."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

ExtractionStatus = Literal["queued", "processing", "completed", "needs_review", "failed"]
FieldReviewStatus = Literal["unreviewed", "accepted", "corrected", "rejected"]
FieldReviewDecision = Literal["accepted", "corrected", "rejected"]


class ExtractedFieldRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    extraction_run_id: UUID
    field_key: str
    ordinal: int
    raw_value: str | None
    normalized_value: Any | None
    user_value: Any | None
    value_type: str
    confidence: Decimal | None
    source_reference: dict[str, Any] | None
    review_status: FieldReviewStatus
    created_at: datetime
    updated_at: datetime


class ExtractedFieldReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_status: FieldReviewDecision
    user_value: Any | None = None

    @model_validator(mode="after")
    def require_user_value_on_correction(self) -> "ExtractedFieldReviewRequest":
        if self.review_status == "corrected" and self.user_value is None:
            raise ValueError("Correction requires a user_value.")
        return self


class ExtractionRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    source_document_file_id: UUID | None
    status: ExtractionStatus
    extractor_version: str
    started_at: datetime | None
    finished_at: datetime | None
    error_code: str | None
    error_summary: str | None
    created_at: datetime
    fields: list[ExtractedFieldRead]

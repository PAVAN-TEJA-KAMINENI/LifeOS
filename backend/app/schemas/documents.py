"""Document metadata data-transfer schemas."""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

DocumentTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)
]
DocumentType = Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)]
DocumentStatus = Literal["uploaded", "processing", "ready", "needs_review", "failed", "archived"]


class DocumentMetadataUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: DocumentTitle | None = None
    document_type: DocumentType | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def require_non_null_title(self) -> Self:
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("Title cannot be null.")
        return self


class DocumentMetadataRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    document_type: str | None
    status: DocumentStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime


class DocumentVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    version_number: int
    original_filename: str
    mime_type: str
    size_bytes: int
    is_current: bool
    uploaded_at: datetime

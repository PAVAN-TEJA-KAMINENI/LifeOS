"""Evidence and verification decision schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

EvidenceType = Literal["document_file", "uploaded", "text"]
VerificationStatus = Literal["approved", "rejected", "needs_more_info"]


class EvidenceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_type: EvidenceType
    document_file_id: UUID | None = None
    storage_key: str | None = None
    note: str | None = None

    @model_validator(mode="after")
    def validate_representation(self) -> "EvidenceCreate":
        if self.evidence_type == "document_file":
            if self.document_file_id is None or self.storage_key is not None:
                raise ValueError(
                    "document_file evidence requires document_file_id and no storage_key."
                )
        elif self.evidence_type == "uploaded":
            if (
                self.document_file_id is not None
                or not self.storage_key
                or not self.storage_key.strip()
            ):
                raise ValueError(
                    "uploaded evidence requires a nonblank storage_key and no document_file_id."
                )
        elif self.evidence_type == "text":
            if (
                self.document_file_id is not None
                or self.storage_key is not None
                or not self.note
                or not self.note.strip()
            ):
                raise ValueError("text evidence requires a nonblank note and no file reference.")
        return self


class EvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    action_id: UUID | None
    obligation_id: UUID | None
    document_file_id: UUID | None
    storage_key: str | None
    evidence_type: EvidenceType
    note: str | None
    created_at: datetime


class VerificationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: VerificationStatus
    evidence_id: UUID | None = None
    note: str | None = None


class VerificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    action_id: UUID | None
    obligation_id: UUID | None
    evidence_id: UUID | None
    status: VerificationStatus
    note: str | None
    verified_at: datetime
    created_at: datetime

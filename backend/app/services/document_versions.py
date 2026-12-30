"""Persist document version metadata supplied by an internal caller."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.models.documents import Document, DocumentFile
from app.schemas.documents import DocumentVersionRead
from app.services.database import EntityNotFound, database_transaction


@dataclass(frozen=True)
class VersionMetadata:
    """Metadata for a file already handled by the caller."""

    storage_key: str
    original_filename: str
    mime_type: str
    size_bytes: int
    sha256: str


def append_document_version(
    sessions: sessionmaker[Session], document_id: UUID, metadata: VersionMetadata
) -> DocumentVersionRead:
    """Append metadata atomically. The caller must establish access before calling."""
    with database_transaction(sessions) as session:
        # Serialize version allocation for this document on PostgreSQL.
        document = session.scalar(
            select(Document).where(Document.id == document_id).with_for_update()
        )
        if document is None:
            raise EntityNotFound("Document not found.")
        latest = session.scalar(
            select(func.max(DocumentFile.version_number)).where(
                DocumentFile.document_id == document_id
            )
        )
        current = session.scalars(
            select(DocumentFile).where(
                DocumentFile.document_id == document_id, DocumentFile.is_current.is_(True)
            )
        )
        for previous in current:
            previous.is_current = False
        # Release the partial unique index before inserting the new current version.
        session.flush()
        version = DocumentFile(
            user_id=document.user_id,
            document_id=document_id,
            version_number=(latest or 0) + 1,
            storage_key=metadata.storage_key,
            original_filename=metadata.original_filename,
            mime_type=metadata.mime_type,
            size_bytes=metadata.size_bytes,
            sha256=metadata.sha256,
            is_current=True,
        )
        session.add(version)
        session.flush()
        return DocumentVersionRead.model_validate(version)

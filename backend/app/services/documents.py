"""Authenticated document management, versioning, and private file access."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.errors import AppError
from app.models.documents import Document, DocumentFile
from app.schemas.documents import DocumentMetadataRead, DocumentMetadataUpdate, DocumentVersionRead
from app.services.audit import record_audit
from app.services.database import EntityNotFound, database_transaction
from app.services.document_metadata import apply_metadata_update
from app.services.document_versions import VersionMetadata, append_document_version
from app.services.jobs import enqueue_job
from app.services.storage import StorageAdapter


class DocumentDetailRead(DocumentMetadataRead):
    versions: list[DocumentVersionRead]
    current_version: DocumentVersionRead | None


class DocumentListItemRead(DocumentMetadataRead):
    current_version: DocumentVersionRead | None
    version_count: int


class ReprocessResponse(BaseModel):
    document_id: UUID
    job_id: UUID
    status: str


def _get_owned_document(session: Session, user_id: UUID, document_id: UUID) -> Document:
    document = session.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user_id)
    )
    if document is None:
        raise AppError("not_found", "Document not found.", status_code=404)
    return document


def _to_detail(session: Session, document: Document) -> DocumentDetailRead:
    files = list(
        session.scalars(
            select(DocumentFile)
            .where(DocumentFile.document_id == document.id)
            .order_by(DocumentFile.version_number.desc())
        )
    )
    versions = [DocumentVersionRead.model_validate(item) for item in files]
    current = next((item for item in versions if item.is_current), None)
    base = DocumentMetadataRead.model_validate(document)
    return DocumentDetailRead(**base.model_dump(), versions=versions, current_version=current)


def create_document(
    sessions: sessionmaker[Session],
    storage: StorageAdapter,
    settings: Settings,
    *,
    user_id: UUID,
    title: str,
    document_type: str | None,
    notes: str | None,
    filename: str,
    declared_mime_type: str,
    data: bytes,
) -> DocumentDetailRead:
    cleaned_title = title.strip()
    if not cleaned_title or len(cleaned_title) > 240:
        raise AppError(
            "invalid_title", "Document title must be 1 to 240 characters.", status_code=422
        )
    cleaned_type = document_type.strip() if document_type else None
    if cleaned_type and len(cleaned_type) > 64:
        raise AppError(
            "invalid_document_type",
            "Document type must be at most 64 characters.",
            status_code=422,
        )
    stored = storage.save(
        data=data,
        original_filename=filename,
        declared_mime_type=declared_mime_type,
        max_bytes=settings.max_upload_bytes,
    )
    try:
        with database_transaction(sessions) as session:
            document = Document(
                user_id=user_id,
                title=cleaned_title,
                document_type=cleaned_type or None,
                notes=notes,
                status="uploaded",
            )
            session.add(document)
            session.flush()
            version = DocumentFile(
                user_id=user_id,
                document_id=document.id,
                version_number=1,
                storage_key=stored.storage_key,
                original_filename=stored.original_filename,
                mime_type=stored.mime_type,
                size_bytes=stored.size_bytes,
                sha256=stored.sha256,
                is_current=True,
            )
            session.add(version)
            session.flush()
            enqueue_job(
                session,
                job_type="extract_document",
                user_id=user_id,
                payload={
                    "document_id": str(document.id),
                    "source_document_file_id": str(version.id),
                },
                dedupe_key=f"extract:{version.id}",
            )
            record_audit(
                session,
                user_id=user_id,
                entity_type="document",
                entity_id=document.id,
                action="document.created",
                metadata={
                    "version_number": 1,
                    "mime_type": stored.mime_type,
                    "size_bytes": stored.size_bytes,
                },
            )
            return _to_detail(session, document)
    except Exception:
        storage.delete(stored.storage_key)
        raise


def list_documents(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    offset: int = 0,
    limit: int = 25,
    status: str | None = None,
    document_type: str | None = None,
    query: str | None = None,
) -> tuple[list[DocumentListItemRead], int]:
    if offset < 0 or not 1 <= limit <= 100:
        raise AppError(
            "invalid_pagination",
            "Offset must be nonnegative and limit must be between 1 and 100.",
            status_code=422,
        )
    filters = [Document.user_id == user_id]
    if status:
        filters.append(Document.status == status)
    if document_type:
        filters.append(Document.document_type == document_type)
    if query and query.strip():
        pattern = f"%{query.strip()}%"
        filters.append(or_(Document.title.ilike(pattern), Document.notes.ilike(pattern)))
    with database_transaction(sessions) as session:
        total = int(session.scalar(select(func.count()).select_from(Document).where(*filters)) or 0)
        docs = list(
            session.scalars(
                select(Document)
                .where(*filters)
                .order_by(Document.created_at.desc(), Document.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        doc_ids = [doc.id for doc in docs]
        versions_by_doc: dict[UUID, list[DocumentFile]] = {}
        if doc_ids:
            for item in session.scalars(
                select(DocumentFile).where(DocumentFile.document_id.in_(doc_ids))
            ):
                versions_by_doc.setdefault(item.document_id, []).append(item)
        items: list[DocumentListItemRead] = []
        for doc in docs:
            files = versions_by_doc.get(doc.id, [])
            current = next((f for f in files if f.is_current), None)
            base = DocumentMetadataRead.model_validate(doc)
            items.append(
                DocumentListItemRead(
                    **base.model_dump(),
                    current_version=DocumentVersionRead.model_validate(current)
                    if current
                    else None,
                    version_count=len(files),
                )
            )
        return items, total


def get_document_detail(
    sessions: sessionmaker[Session], *, user_id: UUID, document_id: UUID
) -> DocumentDetailRead:
    with database_transaction(sessions) as session:
        document = _get_owned_document(session, user_id, document_id)
        return _to_detail(session, document)


def update_document_metadata(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    document_id: UUID,
    update: DocumentMetadataUpdate,
) -> DocumentDetailRead:
    with database_transaction(sessions) as session:
        document = _get_owned_document(session, user_id, document_id)
        apply_metadata_update(document, update)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="document",
            entity_id=document.id,
            action="document.updated",
            metadata={"fields": sorted(update.model_fields_set)},
        )
        return _to_detail(session, document)


def upload_document_version(
    sessions: sessionmaker[Session],
    storage: StorageAdapter,
    settings: Settings,
    *,
    user_id: UUID,
    document_id: UUID,
    filename: str,
    declared_mime_type: str,
    data: bytes,
) -> DocumentVersionRead:
    # Establish ownership BEFORE accepting/persisting bytes on disk.
    with database_transaction(sessions) as session:
        _get_owned_document(session, user_id, document_id)
    stored = storage.save(
        data=data,
        original_filename=filename,
        declared_mime_type=declared_mime_type,
        max_bytes=settings.max_upload_bytes,
    )
    try:
        version = append_document_version(
            sessions,
            document_id,
            VersionMetadata(
                storage_key=stored.storage_key,
                original_filename=stored.original_filename,
                mime_type=stored.mime_type,
                size_bytes=stored.size_bytes,
                sha256=stored.sha256,
            ),
        )
        with database_transaction(sessions) as session:
            doc = _get_owned_document(session, user_id, document_id)
            doc.status = "uploaded"
            enqueue_job(
                session,
                job_type="extract_document",
                user_id=user_id,
                payload={
                    "document_id": str(document_id),
                    "source_document_file_id": str(version.id),
                },
                dedupe_key=f"extract:{version.id}",
            )
            record_audit(
                session,
                user_id=user_id,
                entity_type="document",
                entity_id=document_id,
                action="document.version_uploaded",
                metadata={
                    "version_number": version.version_number,
                    "mime_type": version.mime_type,
                    "size_bytes": version.size_bytes,
                },
            )
        return version
    except EntityNotFound:
        storage.delete(stored.storage_key)
        raise AppError("not_found", "Document not found.", status_code=404) from None
    except Exception:
        storage.delete(stored.storage_key)
        raise


def read_document_file(
    sessions: sessionmaker[Session],
    storage: StorageAdapter,
    *,
    user_id: UUID,
    document_id: UUID,
    file_id: UUID,
) -> tuple[DocumentFile, bytes]:
    with database_transaction(sessions) as session:
        _get_owned_document(session, user_id, document_id)
        file_row = session.scalar(
            select(DocumentFile).where(
                DocumentFile.id == file_id,
                DocumentFile.document_id == document_id,
                DocumentFile.user_id == user_id,
            )
        )
        if file_row is None:
            raise AppError("not_found", "Document file not found.", status_code=404)
        data = storage.read(file_row.storage_key)
        return file_row, data


def enqueue_reprocess(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    document_id: UUID,
) -> ReprocessResponse:
    with database_transaction(sessions) as session:
        document = _get_owned_document(session, user_id, document_id)
        current = session.scalar(
            select(DocumentFile).where(
                DocumentFile.document_id == document_id,
                DocumentFile.is_current.is_(True),
            )
        )
        if current is None:
            raise AppError(
                "no_document_file", "Document has no current file version.", status_code=409
            )
        document.status = "processing"
        job = enqueue_job(
            session,
            job_type="extract_document",
            user_id=user_id,
            payload={"document_id": str(document_id), "source_document_file_id": str(current.id)},
        )
        record_audit(
            session,
            user_id=user_id,
            entity_type="document",
            entity_id=document_id,
            action="document.reprocess_queued",
            metadata={"job_id": str(job.id), "version_number": current.version_number},
        )
        return ReprocessResponse(document_id=document_id, job_id=job.id, status="queued")

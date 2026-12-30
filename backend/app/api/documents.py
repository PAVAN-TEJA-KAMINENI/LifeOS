"""Authenticated document endpoints under /api/v1/documents."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, Query, Response, UploadFile

from app.core.dependencies import AppSettings, CurrentUser, SessionFactory, StorageDep
from app.schemas.common import PageResponse
from app.schemas.documents import DocumentMetadataUpdate, DocumentVersionRead
from app.services.documents import (
    DocumentDetailRead,
    DocumentListItemRead,
    ReprocessResponse,
    create_document,
    enqueue_reprocess,
    get_document_detail,
    list_documents,
    read_document_file,
    update_document_metadata,
    upload_document_version,
)

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


@router.post("", response_model=DocumentDetailRead, status_code=201)
async def upload_document(
    current_user: CurrentUser,
    sessions: SessionFactory,
    storage: StorageDep,
    settings: AppSettings,
    title: Annotated[str, Form()],
    file: Annotated[UploadFile, File()],
    document_type: Annotated[str | None, Form()] = None,
    notes: Annotated[str | None, Form()] = None,
) -> DocumentDetailRead:
    data = await file.read(settings.max_upload_bytes + 1)
    return create_document(
        sessions,
        storage,
        settings,
        user_id=current_user.id,
        title=title,
        document_type=document_type,
        notes=notes,
        filename=file.filename or "document",
        declared_mime_type=file.content_type or "application/octet-stream",
        data=data,
    )


@router.get("", response_model=PageResponse[DocumentListItemRead])
def get_documents(
    current_user: CurrentUser,
    sessions: SessionFactory,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    status: str | None = None,
    document_type: str | None = None,
    q: str | None = None,
) -> PageResponse[DocumentListItemRead]:
    items, total = list_documents(
        sessions,
        user_id=current_user.id,
        offset=offset,
        limit=limit,
        status=status,
        document_type=document_type,
        query=q,
    )
    return PageResponse(items=items, total=total, offset=offset, limit=limit)


@router.get("/{document_id}", response_model=DocumentDetailRead)
def get_document(
    document_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> DocumentDetailRead:
    return get_document_detail(sessions, user_id=current_user.id, document_id=document_id)


@router.patch("/{document_id}", response_model=DocumentDetailRead)
def patch_document(
    document_id: UUID,
    payload: DocumentMetadataUpdate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> DocumentDetailRead:
    return update_document_metadata(
        sessions,
        user_id=current_user.id,
        document_id=document_id,
        update=payload,
    )


@router.get("/{document_id}/files/{file_id}")
def download_document_file(
    document_id: UUID,
    file_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
    storage: StorageDep,
) -> Response:
    file_row, data = read_document_file(
        sessions,
        storage,
        user_id=current_user.id,
        document_id=document_id,
        file_id=file_id,
    )
    safe_name = file_row.original_filename.replace('"', "")
    return Response(
        content=data,
        media_type=file_row.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.post("/{document_id}/versions", response_model=DocumentVersionRead, status_code=201)
async def add_document_version(
    document_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
    storage: StorageDep,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
) -> DocumentVersionRead:
    data = await file.read(settings.max_upload_bytes + 1)
    return upload_document_version(
        sessions,
        storage,
        settings,
        user_id=current_user.id,
        document_id=document_id,
        filename=file.filename or "document",
        declared_mime_type=file.content_type or "application/octet-stream",
        data=data,
    )


@router.post("/{document_id}/reprocess", response_model=ReprocessResponse, status_code=202)
def reprocess_document(
    document_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ReprocessResponse:
    return enqueue_reprocess(sessions, user_id=current_user.id, document_id=document_id)

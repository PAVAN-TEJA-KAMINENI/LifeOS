"""Extraction and field review endpoints under /api/v1."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter

from app.core.dependencies import CurrentUser, SessionFactory, StorageDep
from app.core.errors import AppError
from app.models.documents import Document
from app.schemas.extraction import (
    ExtractedFieldRead,
    ExtractedFieldReviewRequest,
    ExtractionRunRead,
)
from app.services.database import database_transaction
from app.services.extraction import (
    get_latest_extraction,
    list_extractions,
    review_extracted_field,
    run_extraction_for_document,
)

router = APIRouter(prefix="/api/v1", tags=["extraction"])


@router.get("/documents/{document_id}/extractions/latest", response_model=ExtractionRunRead | None)
def read_latest_extraction(
    document_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ExtractionRunRead | None:
    return get_latest_extraction(sessions, user_id=current_user.id, document_id=document_id)


@router.get("/documents/{document_id}/extractions", response_model=list[ExtractionRunRead])
def read_extractions(
    document_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> list[ExtractionRunRead]:
    return list_extractions(sessions, user_id=current_user.id, document_id=document_id)


@router.post("/documents/{document_id}/extractions/run", response_model=ExtractionRunRead)
def trigger_extraction_now(
    document_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
    storage: StorageDep,
) -> ExtractionRunRead:
    """Run deterministic extraction synchronously for immediate local review."""
    with database_transaction(sessions) as session:
        doc = session.get(Document, document_id)
        if doc is None or doc.user_id != current_user.id:
            raise AppError("not_found", "Document not found.", status_code=404)
        run = run_extraction_for_document(session, storage, document_id=document_id)
        run_id = run.id
    result = get_latest_extraction(sessions, user_id=current_user.id, document_id=document_id)
    if result is None or result.id != run_id:
        runs = list_extractions(sessions, user_id=current_user.id, document_id=document_id)
        match = next((r for r in runs if r.id == run_id), None)
        if match is None:
            raise AppError("not_found", "Extraction run not found.", status_code=404)
        return match
    return result


@router.patch("/extracted-fields/{field_id}", response_model=ExtractedFieldRead)
def patch_extracted_field(
    field_id: UUID,
    payload: ExtractedFieldReviewRequest,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ExtractedFieldRead:
    return review_extracted_field(
        sessions,
        user_id=current_user.id,
        field_id=field_id,
        payload=payload,
    )

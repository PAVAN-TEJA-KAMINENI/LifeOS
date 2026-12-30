"""Deterministic document extraction workflow and human review service."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from io import BytesIO
from typing import Protocol
from uuid import UUID

from pypdf import PdfReader
from pypdf.errors import PyPdfError
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.models.documents import Document, DocumentFile, ExtractedField, ExtractionRun
from app.models.obligations import ObligationSuggestion
from app.schemas.extraction import (
    ExtractedFieldRead,
    ExtractedFieldReviewRequest,
    ExtractionRunRead,
)
from app.services.audit import record_audit
from app.services.database import database_transaction
from app.services.electricity_extraction import (
    BillField,
    extract_bill_fields,
    is_electricity_bill,
    payable_bill,
)
from app.services.electricity_review import BILL_FIELDS, normalize_bill_correction
from app.services.extraction_rules import TextSuggestion, suggest_fields
from app.services.storage import StorageAdapter

EXTRACTOR_VERSION = "rules-v2"
MAX_TEXT_EXTRACT_BYTES = 2 * 1024 * 1024  # 2 MiB text extraction limit


class TextExtractionError(Exception):
    """Structured extraction failure recorded on ExtractionRun."""

    def __init__(self, error_code: str, error_summary: str) -> None:
        super().__init__(error_summary)
        self.error_code = error_code
        self.error_summary = error_summary


class TextExtractor(Protocol):
    def extract_text(self, data: bytes, mime_type: str) -> str: ...


class DefaultTextExtractor:
    """Extract selectable PDF text or UTF-8 text. Images require OCR."""

    def extract_text(self, data: bytes, mime_type: str) -> str:
        if mime_type == "text/plain":
            if len(data) > MAX_TEXT_EXTRACT_BYTES:
                raise TextExtractionError(
                    "text_too_large",
                    "Plain text document exceeds the extraction size limit.",
                )
            try:
                return data.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise TextExtractionError(
                    "invalid_utf8",
                    "Plain text document could not be decoded as UTF-8.",
                ) from exc
        if mime_type == "application/pdf":
            try:
                reader = PdfReader(BytesIO(data))
                result = "\n".join(page.extract_text() or "" for page in reader.pages)
            except (PyPdfError, ValueError, OSError) as exc:
                raise TextExtractionError(
                    "pdf_text_failed", "The PDF text could not be extracted."
                ) from exc
            if not result.strip():
                raise TextExtractionError(
                    "ocr_required", "No selectable text was found. OCR is not available."
                )
            if len(result.encode("utf-8")) > MAX_TEXT_EXTRACT_BYTES:
                raise TextExtractionError("text_too_large", "Extracted text exceeds the limit.")
            return result
        if mime_type in {"image/png", "image/jpeg"}:
            raise TextExtractionError(
                "ocr_pending_decision",
                "OCR processing requires an approved OCR deployment decision.",
            )
        raise TextExtractionError(
            "unsupported_document_type",
            f"Unsupported document MIME type '{mime_type}'.",
        )


def run_extraction_for_document(
    session: Session,
    storage: StorageAdapter,
    *,
    document_id: UUID,
    source_document_file_id: UUID | None = None,
    extractor: TextExtractor | None = None,
) -> ExtractionRun:
    """Execute deterministic extraction within the caller's transaction.

    Preserves source_document_file_id, extractor_version, provenance offsets,
    and creates only pending ObligationSuggestion rows (never auto-activates).
    """
    active_extractor = extractor or DefaultTextExtractor()
    document = session.scalar(select(Document).where(Document.id == document_id).with_for_update())
    if document is None:
        raise AppError("not_found", "Document not found.", status_code=404)

    file_row: DocumentFile | None = None
    if source_document_file_id is not None:
        file_row = session.scalar(
            select(DocumentFile).where(
                DocumentFile.id == source_document_file_id,
                DocumentFile.document_id == document_id,
            )
        )
    else:
        file_row = session.scalar(
            select(DocumentFile).where(
                DocumentFile.document_id == document_id,
                DocumentFile.is_current.is_(True),
            )
        )

    now = datetime.now(UTC)
    run = ExtractionRun(
        user_id=document.user_id,
        document_id=document.id,
        source_document_file_id=file_row.id if file_row else None,
        status="processing",
        extractor_version=EXTRACTOR_VERSION,
        started_at=now,
    )
    session.add(run)
    session.flush()
    document.status = "processing"

    if file_row is None:
        run.status = "failed"
        run.error_code = "missing_source_file"
        run.error_summary = "No document file version was available for extraction."
        run.finished_at = datetime.now(UTC)
        document.status = "failed"
        session.flush()
        return run

    try:
        raw_bytes = storage.read(file_row.storage_key)
        text_content = active_extractor.extract_text(raw_bytes, file_row.mime_type)
    except TextExtractionError as exc:
        run.status = "failed"
        run.error_code = exc.error_code
        run.error_summary = exc.error_summary
        run.finished_at = datetime.now(UTC)
        document.status = "failed"
        record_audit(
            session,
            user_id=document.user_id,
            entity_type="extraction_run",
            entity_id=run.id,
            action="extraction.failed",
            metadata={"error_code": exc.error_code, "extractor_version": EXTRACTOR_VERSION},
        )
        session.flush()
        return run
    except AppError as exc:
        run.status = "failed"
        run.error_code = exc.code
        run.error_summary = exc.message
        run.finished_at = datetime.now(UTC)
        document.status = "failed"
        session.flush()
        return run

    is_bill = is_electricity_bill(text_content)
    bill_fields = extract_bill_fields(text_content) if is_bill else []
    suggestions: Sequence[TextSuggestion | BillField] = (
        bill_fields if is_bill else suggest_fields(text_content)
    )
    if is_bill and not document.document_type:
        document.document_type = "electricity_bill"
    ordinals: dict[str, int] = {}
    candidate_due_date: date | None = None
    candidate_amount: Decimal | None = None
    candidate_currency: str | None = None
    first_source_ref: dict[str, object] | None = None

    for suggestion in suggestions:
        ordinal = ordinals.get(suggestion.field, 0)
        ordinals[suggestion.field] = ordinal + 1
        raw_slice = text_content[suggestion.start : suggestion.end]
        source_ref = {
            "source_document_file_id": str(file_row.id),
            "version_number": file_row.version_number,
            "start": suggestion.start,
            "end": suggestion.end,
        }
        if first_source_ref is None:
            first_source_ref = source_ref
        if isinstance(suggestion.value, date):
            normalized: dict[str, object] = {"date": suggestion.value.isoformat()}
            value_type = "date"
            if suggestion.field == "due_date" and candidate_due_date is None:
                candidate_due_date = suggestion.value
        elif isinstance(suggestion.value, Decimal):
            normalized = {
                "amount": str(suggestion.value),
                "currency": suggestion.currency,
            }
            value_type = "money"
            if candidate_amount is None and isinstance(suggestion.value, Decimal):
                candidate_amount = suggestion.value
                candidate_currency = suggestion.currency
        else:
            normalized = {"value": suggestion.value}
            value_type = "integer" if isinstance(suggestion.value, int) else "text"

        session.add(
            ExtractedField(
                user_id=document.user_id,
                extraction_run_id=run.id,
                field_key=suggestion.field,
                ordinal=ordinal,
                raw_value=raw_slice,
                normalized_value=normalized,
                value_type=value_type,
                confidence=Decimal("0.8500"),
                source_reference=source_ref,
                review_status="unreviewed",
            )
        )

    if suggestions:
        run.status = "needs_review"
        document.status = "needs_review"
        should_suggest = (
            payable_bill(bill_fields)
            if is_bill
            else (candidate_due_date is not None and candidate_amount is not None)
        )
        existing = session.scalar(
            select(ObligationSuggestion)
            .where(ObligationSuggestion.document_id == document.id)
            .limit(1)
        )
        if is_bill and existing is not None and existing.status == "pending":
            existing.extraction_run_id = run.id
            existing.candidate_due_date = candidate_due_date
            existing.candidate_amount = candidate_amount
            existing.currency = candidate_currency
        if should_suggest and existing is None:
            session.add(
                ObligationSuggestion(
                    user_id=document.user_id,
                    document_id=document.id,
                    extraction_run_id=run.id,
                    title=document.title,
                    obligation_type="electricity_bill"
                    if is_bill
                    else document.document_type or "general",
                    candidate_due_date=candidate_due_date,
                    candidate_amount=candidate_amount,
                    currency=candidate_currency,
                    confidence=Decimal("0.8500"),
                    reason="Detected explicitly labelled values from extracted text.",
                    source_reference=first_source_ref,
                    status="pending",
                )
            )
    else:
        run.status = "completed"
        document.status = "ready"

    run.finished_at = datetime.now(UTC)
    record_audit(
        session,
        user_id=document.user_id,
        entity_type="extraction_run",
        entity_id=run.id,
        action="extraction.completed",
        metadata={
            "status": run.status,
            "field_count": len(suggestions),
            "extractor_version": EXTRACTOR_VERSION,
        },
    )
    session.flush()
    return run


def _to_run_read(session: Session, run: ExtractionRun) -> ExtractionRunRead:
    fields = list(
        session.scalars(
            select(ExtractedField)
            .where(ExtractedField.extraction_run_id == run.id)
            .order_by(ExtractedField.field_key.asc(), ExtractedField.ordinal.asc())
        )
    )
    return ExtractionRunRead(
        id=run.id,
        document_id=run.document_id,
        source_document_file_id=run.source_document_file_id,
        status=run.status,  # type: ignore[arg-type]
        extractor_version=run.extractor_version,
        started_at=run.started_at,
        finished_at=run.finished_at,
        error_code=run.error_code,
        error_summary=run.error_summary,
        created_at=run.created_at,
        fields=[ExtractedFieldRead.model_validate(f) for f in fields],
    )


def get_latest_extraction(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    document_id: UUID,
) -> ExtractionRunRead | None:
    with database_transaction(sessions) as session:
        doc = session.scalar(
            select(Document.id).where(Document.id == document_id, Document.user_id == user_id)
        )
        if doc is None:
            raise AppError("not_found", "Document not found.", status_code=404)
        run = session.scalar(
            select(ExtractionRun)
            .where(
                ExtractionRun.document_id == document_id,
                ExtractionRun.user_id == user_id,
            )
            .order_by(ExtractionRun.created_at.desc(), ExtractionRun.id.desc())
            .limit(1)
        )
        if run is None:
            return None
        return _to_run_read(session, run)


def list_extractions(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    document_id: UUID,
) -> list[ExtractionRunRead]:
    with database_transaction(sessions) as session:
        doc = session.scalar(
            select(Document.id).where(Document.id == document_id, Document.user_id == user_id)
        )
        if doc is None:
            raise AppError("not_found", "Document not found.", status_code=404)
        runs = list(
            session.scalars(
                select(ExtractionRun)
                .where(
                    ExtractionRun.document_id == document_id,
                    ExtractionRun.user_id == user_id,
                )
                .order_by(ExtractionRun.created_at.desc(), ExtractionRun.id.desc())
            )
        )
        return [_to_run_read(session, run) for run in runs]


def review_extracted_field(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    field_id: UUID,
    payload: ExtractedFieldReviewRequest,
) -> ExtractedFieldRead:
    """Record accept/correct/reject while preserving raw_value and normalized_value."""
    with database_transaction(sessions) as session:
        field = session.scalar(
            select(ExtractedField).where(
                ExtractedField.id == field_id,
                ExtractedField.user_id == user_id,
            )
        )
        if field is None:
            raise AppError("not_found", "Extracted field not found.", status_code=404)
        previous_status = field.review_status
        field.review_status = payload.review_status
        if payload.review_status == "corrected":
            field.user_value = (
                normalize_bill_correction(field.field_key, payload.user_value)
                if field.field_key in BILL_FIELDS
                else payload.user_value
            )
        elif payload.review_status == "accepted":
            # Keep original raw/normalized values; store user_value only if explicitly supplied.
            if payload.user_value is not None:
                field.user_value = payload.user_value
        session.flush()

        # Keep a pending payment proposal aligned with saved field corrections.
        run = session.get(ExtractionRun, field.extraction_run_id)
        if run is not None:
            bill_fields = list(
                session.scalars(
                    select(ExtractedField).where(ExtractedField.extraction_run_id == run.id)
                )
            )
            keys = {item.field_key for item in bill_fields}
            if {"bill_date", "consumer_number"}.issubset(keys):
                pending = session.scalar(
                    select(ObligationSuggestion).where(
                        ObligationSuggestion.extraction_run_id == run.id,
                        ObligationSuggestion.status == "pending",
                    )
                )
                if pending is not None:
                    try:
                        from app.services.electricity_review import bill_payment_values

                        due, amount, currency = bill_payment_values(bill_fields)
                        pending.candidate_due_date = due
                        pending.candidate_amount = amount
                        pending.currency = currency
                    except AppError:
                        pass  # Confirmation also checks the current reviewed values.

        # If all fields in this run have been reviewed, mark the run and document ready.
        remaining_unreviewed = session.scalar(
            select(ExtractedField.id)
            .where(
                ExtractedField.extraction_run_id == field.extraction_run_id,
                ExtractedField.review_status == "unreviewed",
            )
            .limit(1)
        )
        if remaining_unreviewed is None:
            run = session.get(ExtractionRun, field.extraction_run_id)
            if run is not None and run.status == "needs_review":
                run.status = "completed"
                document = session.get(Document, run.document_id)
                if document is not None and document.status == "needs_review":
                    document.status = "ready"

        record_audit(
            session,
            user_id=user_id,
            entity_type="extracted_field",
            entity_id=field.id,
            action=f"extraction_field.{payload.review_status}",
            metadata={
                "field_key": field.field_key,
                "previous_status": previous_status,
                "new_status": payload.review_status,
            },
        )
        return ExtractedFieldRead.model_validate(field)

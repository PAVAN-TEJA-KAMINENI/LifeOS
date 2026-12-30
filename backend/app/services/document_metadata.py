"""Apply validated metadata changes to an already supplied document."""

from app.models.documents import Document
from app.schemas.documents import DocumentMetadataUpdate


def apply_metadata_update(document: Document, update: DocumentMetadataUpdate) -> None:
    """Apply only supplied fields. The caller owns the transaction and persistence."""
    if "title" in update.model_fields_set and update.title is not None:
        document.title = update.title
    if "document_type" in update.model_fields_set:
        document.document_type = update.document_type
    if "notes" in update.model_fields_set:
        document.notes = update.notes

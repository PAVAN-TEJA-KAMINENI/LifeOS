"""Offline document metadata schema tests."""

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models.documents import Document
from app.schemas.documents import DocumentMetadataRead, DocumentMetadataUpdate, DocumentVersionRead
from app.services.document_metadata import apply_metadata_update


def test_metadata_update_distinguishes_omitted_and_null():
    assert DocumentMetadataUpdate().model_dump(exclude_unset=True) == {}
    assert DocumentMetadataUpdate(notes=None).model_dump(exclude_unset=True) == {"notes": None}
    assert DocumentMetadataUpdate(title="  Report  ").title == "Report"


def test_apply_metadata_update_preserves_unspecified_fields():
    document = Document(title="Original", document_type="invoice", notes="memo", status="ready")
    apply_metadata_update(document, DocumentMetadataUpdate(title=" Updated ", notes=None))
    assert document.title == "Updated"
    assert document.document_type == "invoice"
    assert document.notes is None
    assert document.status == "ready"


@pytest.mark.parametrize("values", [{"title": None}, {"title": "  "}, {"status": "ready"}])
def test_invalid_metadata_updates(values):
    with pytest.raises(ValidationError):
        DocumentMetadataUpdate.model_validate(values)


def test_document_and_version_response_shapes():
    now = datetime.now(UTC)
    document = SimpleNamespace(
        id=uuid4(),
        title="Report",
        document_type=None,
        status="uploaded",
        notes=None,
        created_at=now,
        updated_at=now,
    )
    version = SimpleNamespace(
        id=uuid4(),
        document_id=document.id,
        version_number=1,
        original_filename="report.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        is_current=True,
        uploaded_at=now,
    )
    assert DocumentMetadataRead.model_validate(document).id == document.id
    assert DocumentVersionRead.model_validate(version).version_number == 1

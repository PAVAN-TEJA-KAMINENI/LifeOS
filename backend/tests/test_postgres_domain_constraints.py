"""Live checks for the M1 occurrence and evidence constraints."""

from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateSchema

from alembic import command
from app.models import (
    Document,
    DocumentFile,
    Evidence,
    Obligation,
    ObligationSchedule,
    User,
    Verification,
)
from app.repositories.base import Repository
from app.services.database import DatabaseOperationError, DatabaseService, database_transaction


@pytest.fixture
def records(postgres_engine):
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    with postgres_engine.connect() as connection:
        transaction = connection.begin()
        try:
            schema = f"lifeos_test_{uuid4().hex}"
            connection.execute(CreateSchema(schema))
            connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}"')
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            sessions = sessionmaker(
                bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
            )
            user = DatabaseService(sessions, User).create(User(email="constraints@example.test"))
            schedule = DatabaseService(sessions, ObligationSchedule).create(
                ObligationSchedule(
                    user_id=user.id,
                    title="Monthly",
                    frequency="monthly",
                    interval_count=1,
                    anchor_date=date(2026, 1, 31),
                    next_due_date=date(2026, 1, 31),
                    timezone="Asia/Kolkata",
                )
            )
            document = DatabaseService(sessions, Document).create(
                Document(user_id=user.id, title="Sample")
            )
            file = DatabaseService(sessions, DocumentFile).create(
                DocumentFile(
                    user_id=user.id,
                    document_id=document.id,
                    version_number=1,
                    storage_key="test/file",
                    original_filename="sample.pdf",
                    mime_type="application/pdf",
                    size_bytes=1,
                    sha256="a" * 64,
                )
            )
            yield sessions, user.id, schedule.id, file.id
        finally:
            transaction.rollback()


def scheduled(user_id, schedule_id, **changes):
    values = {
        "user_id": user_id,
        "schedule_id": schedule_id,
        "occurrence_date": date(2026, 1, 31),
        "due_date": date(2026, 1, 31),
        "title": "Occurrence",
        "obligation_type": "test",
        "source_type": "recurring",
    }
    values.update(changes)
    return Obligation(**values)


def test_occurrence_pair_uniqueness_and_due_date(records):
    sessions, user_id, schedule_id, _ = records
    obligations = DatabaseService(sessions, Obligation)
    with pytest.raises(DatabaseOperationError, match="constraint"):
        obligations.create(scheduled(user_id, schedule_id, occurrence_date=None))
    with pytest.raises(DatabaseOperationError, match="constraint"):
        obligations.create(scheduled(user_id, None))
    current = obligations.create(scheduled(user_id, schedule_id))
    with pytest.raises(DatabaseOperationError, match="constraint"):
        obligations.create(scheduled(user_id, schedule_id))
    changed = obligations.update(
        current.id, lambda item: setattr(item, "due_date", date(2026, 2, 3))
    )
    assert changed.occurrence_date == date(2026, 1, 31)
    assert changed.due_date == date(2026, 2, 3)
    with pytest.raises(DatabaseOperationError, match="constraint"):
        obligations.create(scheduled(user_id, schedule_id, due_date=date(2026, 3, 1)))


def test_superseded_and_cancelled_occurrences(records):
    sessions, user_id, schedule_id, _ = records
    obligations = DatabaseService(sessions, Obligation)
    old = obligations.create(scheduled(user_id, schedule_id, status="superseded"))
    current = obligations.create(scheduled(user_id, schedule_id, supersedes_obligation_id=old.id))
    obligations.update(current.id, lambda item: setattr(item, "status", "cancelled"))
    with pytest.raises(DatabaseOperationError, match="constraint"):
        obligations.create(scheduled(user_id, schedule_id))
    assert obligations.get(old.id).status == "superseded"


@pytest.mark.parametrize(
    ("kind", "file_ref", "storage", "note", "valid"),
    [
        ("document_file", True, None, None, True),
        ("document_file", True, None, "optional", True),
        ("uploaded", False, "test/upload", None, True),
        ("uploaded", False, "test/upload", "optional", True),
        ("text", False, None, "written", True),
        ("document_file", False, None, "note", False),
        ("document_file", True, "test/upload", None, False),
        ("uploaded", False, "   ", None, False),
        ("uploaded", True, "test/upload", None, False),
        ("text", False, None, "   ", False),
        ("text", True, None, "written", False),
        ("unknown", False, None, "written", False),
    ],
)
def test_evidence_representations(records, kind, file_ref, storage, note, valid):
    sessions, user_id, schedule_id, file_id = records
    obligation = DatabaseService(sessions, Obligation).create(scheduled(user_id, schedule_id))
    evidence = DatabaseService(sessions, Evidence)
    item = Evidence(
        user_id=user_id,
        obligation_id=obligation.id,
        evidence_type=kind,
        document_file_id=file_id if file_ref else None,
        storage_key=storage,
        note=note,
    )
    if valid:
        assert evidence.create(item).evidence_type == kind
    else:
        with pytest.raises(DatabaseOperationError, match="constraint"):
            evidence.create(item)


def test_failed_transaction_preserves_history(records):
    sessions, user_id, schedule_id, _ = records
    obligations = DatabaseService(sessions, Obligation)
    original = obligations.create(scheduled(user_id, schedule_id))
    verification = DatabaseService(sessions, Verification).create(
        Verification(
            user_id=user_id,
            obligation_id=original.id,
            status="approved",
            verified_at=datetime.now(UTC),
        )
    )
    with pytest.raises(ValueError, match="cancel"):
        with database_transaction(sessions) as session:
            old = Repository(session, Obligation).get(original.id)
            old.status = "superseded"
            session.flush()
            Repository(session, Obligation).add(
                scheduled(user_id, schedule_id, supersedes_obligation_id=original.id)
            )
            raise ValueError("cancel")
    assert obligations.get(original.id).status == "proposed"
    assert obligations.page(filters=(Obligation.schedule_id == schedule_id,)).total == 1
    assert DatabaseService(sessions, Verification).get(verification.id).obligation_id == original.id

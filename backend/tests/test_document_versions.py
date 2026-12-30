"""Exercise version metadata persistence without external file storage."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.documents import Document, DocumentFile, User
from app.services.database import DatabaseOperationError, EntityNotFound
from app.services.document_versions import VersionMetadata, append_document_version


@pytest.fixture
def version_store():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def register_now(connection, _record):
        connection.create_function(
            "now", 0, lambda: datetime.now(UTC).replace(tzinfo=None).isoformat(" ")
        )

    Base.metadata.create_all(
        engine, tables=[User.__table__, Document.__table__, DocumentFile.__table__]
    )
    # SQLite needs its own predicate for the PostgreSQL partial index.
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP INDEX uq_document_files_current")
        connection.exec_driver_sql(
            "CREATE UNIQUE INDEX uq_document_files_current ON document_files (document_id) "
            "WHERE is_current = 1"
        )
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions.begin() as session:
        user = User(email="example@example.invalid")
        session.add(user)
        session.flush()
        document = Document(user_id=user.id, title="Example")
        session.add(document)
        session.flush()
        document_id = document.id
    try:
        yield sessions, document_id
    finally:
        engine.dispose()


def metadata(key: str) -> VersionMetadata:
    return VersionMetadata(key, "example.pdf", "application/pdf", 12, "a" * 64)


def test_versions_keep_history_and_only_latest_current(version_store):
    sessions, document_id = version_store
    first = append_document_version(sessions, document_id, metadata("first"))
    second = append_document_version(sessions, document_id, metadata("second"))
    assert (first.version_number, second.version_number) == (1, 2)
    with sessions() as session:
        versions = list(session.scalars(select(DocumentFile).order_by(DocumentFile.version_number)))
        assert [version.is_current for version in versions] == [False, True]


def test_failed_append_rolls_back_current_change(version_store):
    sessions, document_id = version_store
    first = append_document_version(sessions, document_id, metadata("same"))
    with pytest.raises(DatabaseOperationError):
        append_document_version(sessions, document_id, metadata("same"))
    with sessions() as session:
        versions = list(session.scalars(select(DocumentFile)))
        assert len(versions) == 1
        assert versions[0].id == first.id
        assert versions[0].is_current


def test_missing_document(version_store):
    sessions, _ = version_store
    with pytest.raises(EntityNotFound):
        append_document_version(sessions, uuid4(), metadata("unused"))

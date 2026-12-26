"""Opt-in repository and constraint tests in a disposable PostgreSQL schema."""

from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateSchema

from alembic import command
from app.models import Document, DocumentFile, ExtractionRun, User
from app.repositories.base import Repository
from app.services.database import DatabaseOperationError, DatabaseService, database_transaction


def test_repository_constraints_and_rollback(postgres_engine) -> None:
    engine = postgres_engine
    schema = f"lifeos_test_{uuid4().hex}"
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(CreateSchema(schema))
            connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}"')
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            sessions = sessionmaker(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )
            users = DatabaseService(sessions, User)
            documents = DatabaseService(sessions, Document)
            user = users.create(User(email="sample@example.test"))
            with pytest.raises(DatabaseOperationError, match="constraint"):
                users.create(User(email="sample@example.test"))
            with pytest.raises(DatabaseOperationError, match="constraint"):
                documents.create(Document(user_id=uuid4(), title="Missing parent"))
            document = documents.create(Document(user_id=user.id, title="Sample"))
            assert documents.get(document.id).title == "Sample"
            assert documents.page(filters=(Document.user_id == user.id,)).total == 1

            files = DatabaseService(sessions, DocumentFile)
            runs = DatabaseService(sessions, ExtractionRun)
            source = files.create(
                DocumentFile(
                    user_id=user.id,
                    document_id=document.id,
                    version_number=1,
                    storage_key="sample/one",
                    original_filename="one.pdf",
                    mime_type="application/pdf",
                    size_bytes=1,
                    sha256="a" * 64,
                    is_current=True,
                )
            )
            with pytest.raises(DatabaseOperationError, match="constraint"):
                files.create(
                    DocumentFile(
                        user_id=user.id,
                        document_id=document.id,
                        version_number=2,
                        storage_key="sample/two",
                        original_filename="two.pdf",
                        mime_type="application/pdf",
                        size_bytes=1,
                        sha256="b" * 64,
                        is_current=True,
                    )
                )
            runs.create(
                ExtractionRun(
                    user_id=user.id,
                    document_id=document.id,
                    source_document_file_id=source.id,
                    extractor_version="test",
                )
            )
            other_document = documents.create(Document(user_id=user.id, title="Other"))
            with pytest.raises(DatabaseOperationError, match="constraint"):
                runs.create(
                    ExtractionRun(
                        user_id=user.id,
                        document_id=other_document.id,
                        source_document_file_id=source.id,
                        extractor_version="test",
                    )
                )
            with pytest.raises(DatabaseOperationError, match="constraint"):
                documents.create(Document(user_id=user.id, title="Invalid", status="invalid"))

            with database_transaction(sessions) as session:
                Repository(session, Document).add(Document(user_id=user.id, title="Committed"))
                Repository(session, Document).add(Document(user_id=user.id, title="Also committed"))
            assert documents.page().total == 4
            with pytest.raises(ValueError):
                with database_transaction(sessions) as session:
                    Repository(session, Document).add(
                        Document(user_id=user.id, title="Rolled back")
                    )
                    raise ValueError("cancel")
            assert documents.page().total == 4

        finally:
            transaction.rollback()

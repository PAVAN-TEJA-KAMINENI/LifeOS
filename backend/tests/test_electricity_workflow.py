"""Exercise the electricity domain workflow in an isolated in-memory database."""

from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import DefaultClause, MetaData, create_engine, event, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles, deregister
from sqlalchemy.orm import sessionmaker

from app.models import Base, Document, DocumentFile, User
from app.models.obligations import Action, ObligationDocument, ObligationSuggestion
from app.services.database import database_transaction
from app.services.extraction import run_extraction_for_document
from app.services.obligations import accept_suggestion

SAMPLE = Path(__file__).parent / "fixtures" / "electricity_bill_sample.pdf"


def test_bill_extraction_approval_and_reprocessing():
    # Adapt PostgreSQL-only types/defaults on copied metadata for this local test.
    @compiles(JSONB, "sqlite")
    def sqlite_jsonb(_type, _compiler, **_kw):
        return "JSON"

    metadata = MetaData()
    for table in Base.metadata.sorted_tables:
        table.to_metadata(metadata)
    for table in metadata.tables.values():
        for column in table.columns:
            default = column.server_default
            if isinstance(default, DefaultClause) and "::jsonb" in str(default.arg):
                column.server_default = DefaultClause(text(str(default.arg).replace("::jsonb", "")))

    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def sqlite_now(connection, _record):
        connection.create_function(
            "now", 0, lambda: datetime.now(UTC).replace(tzinfo=None).isoformat(" ")
        )
        connection.create_function("btrim", 1, lambda value: value.strip() if value else value)

    class SampleBytes:
        def read(self, _key):
            return SAMPLE.read_bytes()

    try:
        metadata.create_all(engine)
        sessions = sessionmaker(bind=engine, expire_on_commit=False)
        with sessions.begin() as session:
            user = User(email="sample@example.invalid")
            session.add(user)
            session.flush()
            document = Document(user_id=user.id, title="Electricity bill")
            session.add(document)
            session.flush()
            session.add(
                DocumentFile(
                    user_id=user.id,
                    document_id=document.id,
                    version_number=1,
                    storage_key="sample",
                    original_filename="bill.pdf",
                    mime_type="application/pdf",
                    size_bytes=SAMPLE.stat().st_size,
                    sha256="a" * 64,
                    is_current=True,
                )
            )
            session.flush()
            user_id, document_id = user.id, document.id
        with database_transaction(sessions) as session:
            run = run_extraction_for_document(session, SampleBytes(), document_id=document_id)  # type: ignore[arg-type]
            assert run.status == "needs_review"
        with sessions() as session:
            suggestions = list(session.scalars(select(ObligationSuggestion)))
            assert len(suggestions) == 1
            suggestion_id = suggestions[0].id
        obligation = accept_suggestion(sessions, user_id=user_id, suggestion_id=suggestion_id)
        with database_transaction(sessions) as session:
            run_extraction_for_document(session, SampleBytes(), document_id=document_id)  # type: ignore[arg-type]
        with sessions() as session:
            assert len(list(session.scalars(select(ObligationSuggestion)))) == 1
            assert session.scalar(select(Action).where(Action.obligation_id == obligation.id))
            assert session.scalar(
                select(ObligationDocument).where(
                    ObligationDocument.obligation_id == obligation.id,
                    ObligationDocument.document_id == document_id,
                )
            )
    finally:
        engine.dispose()
        deregister(JSONB)

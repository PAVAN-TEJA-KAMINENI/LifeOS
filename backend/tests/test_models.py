"""Metadata and PostgreSQL DDL tests without a database server."""

from sqlalchemy import CheckConstraint, create_mock_engine
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers

from app.models import Base


def test_domain_mappings_configure() -> None:
    configure_mappers()
    assert {
        "users",
        "user_settings",
        "oauth_accounts",
        "user_sessions",
        "oauth_states",
        "documents",
        "document_files",
        "extraction_runs",
        "extracted_fields",
        "assets",
        "asset_documents",
        "obligation_schedules",
        "obligations",
        "obligation_documents",
        "obligation_suggestions",
        "actions",
        "action_dependencies",
        "evidence",
        "verifications",
        "reminders",
        "notifications",
        "notification_attempts",
        "background_jobs",
        "audit_logs",
    } == set(Base.metadata.tables)


def test_postgresql_ddl_compiles() -> None:
    statements: list[str] = []
    dialect = postgresql.dialect()

    def collect(statement: object, *args: object, **kwargs: object) -> None:
        statements.append(str(statement.compile(dialect=dialect)))  # type: ignore[attr-defined]

    engine = create_mock_engine("postgresql+psycopg://", collect)
    Base.metadata.create_all(engine, checkfirst=False)
    assert any("CREATE TABLE documents" in statement for statement in statements)
    assert any("JSONB" in statement for statement in statements)
    assert any("uq_document_files_current" in statement for statement in statements)


def test_exclusive_evidence_targets_are_declared() -> None:
    for table_name in ("evidence", "verifications"):
        constraints = Base.metadata.tables[table_name].constraints
        assert any(
            isinstance(constraint, CheckConstraint) and "one_target" in str(constraint.name)
            for constraint in constraints
        )

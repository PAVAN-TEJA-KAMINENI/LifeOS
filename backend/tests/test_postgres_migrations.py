"""Opt-in PostgreSQL migration integration test."""

from pathlib import Path
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.schema import CreateSchema

from alembic import command
from app.models import Base


def test_migration_round_trip(postgres_engine) -> None:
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
            tables = set(inspect(connection).get_table_names(schema=schema))
            assert set(Base.metadata.tables) <= tables
            migration_context = MigrationContext.configure(connection, opts={"compare_type": True})
            assert compare_metadata(migration_context, Base.metadata) == []
            command.downgrade(config, "0002_extraction_provenance")
            command.upgrade(config, "head")
            assert (
                compare_metadata(
                    MigrationContext.configure(connection, opts={"compare_type": True}),
                    Base.metadata,
                )
                == []
            )
            command.downgrade(config, "base")
            remaining = set(inspect(connection).get_table_names(schema=schema))
            assert not (set(Base.metadata.tables) & remaining)
            command.upgrade(config, "head")
            restored = set(inspect(connection).get_table_names(schema=schema))
            assert set(Base.metadata.tables) <= restored
        finally:
            transaction.rollback()

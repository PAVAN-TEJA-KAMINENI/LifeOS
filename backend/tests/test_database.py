"""Database infrastructure tests without a PostgreSQL server."""

from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.database import (
    DatabaseConfigurationError,
    check_database_connection,
    create_database_engine,
    create_session_factory,
)


def test_database_url_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LIFEOS_DATABASE_URL", "postgresql+psycopg://localhost/lifeos_test")
    assert Settings().database_url == "postgresql+psycopg://localhost/lifeos_test"


@pytest.mark.parametrize(
    "url", [None, "invalid", "sqlite:///test.db", "postgresql+psycopg://localhost"]
)
def test_invalid_database_configuration(url: str | None) -> None:
    with pytest.raises(DatabaseConfigurationError):
        create_database_engine(Settings(database_url=url))


def test_engine_and_session_factory() -> None:
    engine = create_database_engine(
        Settings(database_url="postgresql+psycopg://localhost/lifeos_test")
    )
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.dialect.driver == "psycopg"
        factory = create_session_factory(engine)
        with factory() as session:
            assert session.get_bind() is engine
    finally:
        engine.dispose()


def test_connection_check_executes_query() -> None:
    engine = MagicMock()
    connection = engine.connect.return_value.__enter__.return_value
    connection.execute.return_value.scalar_one.return_value = 1
    assert check_database_connection(engine) is True
    assert str(connection.execute.call_args.args[0]) == "SELECT 1"


def test_connection_check_handles_failure() -> None:
    engine = MagicMock()
    engine.connect.side_effect = SQLAlchemyError("connection failed")
    assert check_database_connection(engine) is False

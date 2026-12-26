"""Shared application test fixtures."""

import pytest
from fastapi import FastAPI

from app.core.config import Settings
from app.main import create_app


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-postgres",
        action="store_true",
        default=False,
        help="Run integration tests against a dedicated PostgreSQL test database",
    )


@pytest.fixture
def application() -> FastAPI:
    return create_app(Settings(environment="test"))


@pytest.fixture
def postgres_engine(request: pytest.FixtureRequest):
    """Allow live tests only against the dedicated test database."""
    if not request.config.getoption("--run-postgres"):
        pytest.skip("Use --run-postgres with a dedicated test database.")

    from sqlalchemy import text

    from app.core.config import get_settings
    from app.core.database import create_database_engine

    engine = create_database_engine(get_settings())
    try:
        if engine.url.database != "lifeos_test":
            pytest.fail("PostgreSQL tests require database lifeos_test.", pytrace=False)
        with engine.connect() as connection:
            if connection.scalar(text("SELECT current_database()")) != "lifeos_test":
                pytest.fail("PostgreSQL tests require database lifeos_test.", pytrace=False)
        yield engine
    finally:
        engine.dispose()

"""PostgreSQL engine, sessions, and connectivity checks."""

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings


class DatabaseConfigurationError(ValueError):
    """The database connection is not configured in a supported format."""


def create_database_engine(settings: Settings) -> Engine:
    """Create a synchronous engine without opening a connection."""
    if not settings.database_url:
        raise DatabaseConfigurationError("Database URL is not configured.")
    try:
        url = make_url(settings.database_url)
    except (ArgumentError, ValueError):
        raise DatabaseConfigurationError("Database URL is invalid.") from None
    if url.drivername != "postgresql+psycopg" or not url.database:
        raise DatabaseConfigurationError("Use a PostgreSQL Psycopg URL with a database name.")
    return create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 5})


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create sessions bound to the supplied engine."""
    return sessionmaker(bind=engine, expire_on_commit=False)


def check_database_connection(engine: Engine) -> bool:
    """Check a real connection with a minimal query."""
    try:
        with engine.connect() as connection:
            return bool(connection.execute(text("SELECT 1")).scalar_one() == 1)
    except SQLAlchemyError:
        return False

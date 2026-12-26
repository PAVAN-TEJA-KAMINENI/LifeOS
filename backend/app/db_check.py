"""Run a standalone database connectivity check."""

from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.database import (
    DatabaseConfigurationError,
    check_database_connection,
    create_database_engine,
)


def main() -> int:
    try:
        engine = create_database_engine(get_settings())
    except (DatabaseConfigurationError, SQLAlchemyError, ValueError):
        print("Database configuration is missing or invalid.")
        return 2
    try:
        if check_database_connection(engine):
            print("Database connection successful.")
            return 0
        print("Database connection failed. Check the server and connection settings.")
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())

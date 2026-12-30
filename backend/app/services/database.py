"""Transaction boundaries for internal database operations."""

import logging
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from typing import TypeVar

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.sql.elements import ColumnElement

from app.repositories.base import Identity, Page, Repository

logger = logging.getLogger(__name__)
ResultT = TypeVar("ResultT")


class DatabaseOperationError(Exception):
    """A database operation could not be completed."""


class EntityNotFound(DatabaseOperationError):
    """The requested record does not exist."""


def _safe_db_diagnostics(
    exc: SQLAlchemyError,
    *,
    operation: str | None = None,
    step: str | None = None,
) -> dict[str, str]:
    """Extract only safe structural metadata from a database exception."""
    details: dict[str, str] = {}
    if operation:
        details["operation"] = operation
    if step:
        details["step"] = step
    details["error_type"] = type(exc).__name__
    if getattr(exc, "connection_invalidated", False):
        details["connection_invalidated"] = "true"
    orig = getattr(exc, "orig", None)
    if orig is None:
        return details
    details["driver_error_type"] = type(orig).__name__
    diag = getattr(orig, "diag", None)
    sqlstate = (
        getattr(orig, "sqlstate", None)
        or getattr(orig, "pgcode", None)
        or (getattr(diag, "sqlstate", None) if diag is not None else None)
    )
    if isinstance(sqlstate, str) and sqlstate:
        details["sqlstate"] = sqlstate
    if diag is not None:
        for attr in (
            "severity_nonlocalized",
            "schema_name",
            "table_name",
            "column_name",
            "constraint_name",
            "datatype_name",
        ):
            value = getattr(diag, attr, None)
            if isinstance(value, str) and value:
                details[attr] = value
    return details


def _log_database_error(
    exc: SQLAlchemyError,
    *,
    operation: str | None = None,
    step: str | None = None,
) -> None:
    """Log safe temporary diagnostics without parameters, messages, or secrets."""
    details = _safe_db_diagnostics(exc, operation=operation, step=step)
    summary = ", ".join(f"{key}={value}" for key, value in details.items())
    logger.error("Database transaction failed (%s)", summary)


@contextmanager
def database_transaction(
    sessions: sessionmaker[Session],
    *,
    operation: str | None = None,
    stage: dict[str, str] | None = None,
) -> Iterator[Session]:
    """Share one transaction across repositories and roll back on any exception."""
    try:
        with sessions() as session, session.begin():
            yield session
    except IntegrityError as exc:
        _log_database_error(exc, operation=operation, step=stage.get("step") if stage else None)
        raise DatabaseOperationError("Database constraint failed.") from None
    except SQLAlchemyError as exc:
        _log_database_error(exc, operation=operation, step=stage.get("step") if stage else None)
        raise DatabaseOperationError("Database operation failed.") from None


class DatabaseService[ModelT: DeclarativeBase]:
    """Internal service for a mapped entity. It is not an API access boundary."""

    def __init__(self, sessions: sessionmaker[Session], model: type[ModelT]) -> None:
        self.sessions = sessions
        self.model = model

    def _transaction(self, operation: Callable[[Repository[ModelT]], ResultT]) -> ResultT:
        with database_transaction(self.sessions) as session:
            return operation(Repository(session, self.model))

    def get(self, identity: Identity) -> ModelT:
        def operation(repository: Repository[ModelT]) -> ModelT:
            entity = repository.get(identity)
            if entity is None:
                raise EntityNotFound("Record not found.")
            return entity

        return self._transaction(operation)

    def create(self, entity: ModelT) -> ModelT:
        return self._transaction(lambda repository: repository.add(entity))

    def update(self, identity: Identity, change: Callable[[ModelT], None]) -> ModelT:
        def operation(repository: Repository[ModelT]) -> ModelT:
            entity = repository.get(identity)
            if entity is None:
                raise EntityNotFound("Record not found.")
            change(entity)
            repository.session.flush()
            return entity

        return self._transaction(operation)

    def page(
        self,
        *,
        offset: int = 0,
        limit: int = 50,
        filters: Sequence[ColumnElement[bool]] = (),
    ) -> Page[ModelT]:
        return self._transaction(
            lambda repository: repository.page(offset=offset, limit=limit, filters=filters)
        )

"""Transaction boundaries for internal database operations."""

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from typing import TypeVar

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.sql.elements import ColumnElement

from app.repositories.base import Identity, Page, Repository

ResultT = TypeVar("ResultT")


class DatabaseOperationError(Exception):
    """A database operation could not be completed."""


class EntityNotFound(DatabaseOperationError):
    """The requested record does not exist."""


@contextmanager
def database_transaction(sessions: sessionmaker[Session]) -> Iterator[Session]:
    """Share one transaction across repositories and roll back on any exception."""
    try:
        with sessions() as session, session.begin():
            yield session
    except IntegrityError:
        raise DatabaseOperationError("Database constraint failed.") from None
    except SQLAlchemyError:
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

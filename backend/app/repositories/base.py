"""Internal, transaction-bound SQLAlchemy repository operations."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import DeclarativeBase, Session
from sqlalchemy.sql.elements import ColumnElement

Identity = UUID | tuple[UUID, ...]


@dataclass(frozen=True)
class Page[ModelT: DeclarativeBase]:
    items: list[ModelT]
    total: int
    offset: int
    limit: int


class Repository[ModelT: DeclarativeBase]:
    """Internal persistence operations. Callers own the transaction."""

    def __init__(self, session: Session, model: type[ModelT]) -> None:
        self.session = session
        self.model = model

    def get(self, identity: Identity) -> ModelT | None:
        return self.session.get(self.model, identity)

    def add(self, entity: ModelT) -> ModelT:
        self.session.add(entity)
        self.session.flush()
        return entity

    def page(
        self,
        *,
        offset: int = 0,
        limit: int = 50,
        filters: Sequence[ColumnElement[bool]] = (),
    ) -> Page[ModelT]:
        if offset < 0 or not 1 <= limit <= 100:
            raise ValueError("Offset must be nonnegative and limit must be between 1 and 100.")
        total = self.session.scalar(select(func.count()).select_from(self.model).where(*filters))
        statement = (
            select(self.model)
            .where(*filters)
            .order_by(*inspect(self.model).primary_key)
            .offset(offset)
            .limit(limit)
        )
        items = list(self.session.scalars(statement))
        return Page(items=items, total=int(total or 0), offset=offset, limit=limit)

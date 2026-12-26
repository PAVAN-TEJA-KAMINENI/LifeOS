"""Exercise internal transaction boundaries without external services."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy import String, Uuid, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from app.repositories.base import Repository
from app.services.database import (
    DatabaseOperationError,
    DatabaseService,
    EntityNotFound,
    database_transaction,
)


class SampleBase(DeclarativeBase):
    pass


class Sample(SampleBase):
    __tablename__ = "samples"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(80), unique=True)


@pytest.fixture
def service():
    engine = create_engine("sqlite://")
    SampleBase.metadata.create_all(engine)
    try:
        yield DatabaseService(sessionmaker(bind=engine, expire_on_commit=False), Sample)
    finally:
        engine.dispose()


def test_create_get_update_and_page(service):
    first = service.create(Sample(name="alpha"))
    service.create(Sample(name="beta"))
    assert service.get(first.id).name == "alpha"
    updated = service.update(first.id, lambda item: setattr(item, "name", "gamma"))
    assert updated.name == "gamma"
    page = service.page(limit=1, offset=0, filters=(Sample.name == "gamma",))
    assert page.total == 1
    assert [item.name for item in page.items] == ["gamma"]
    assert service.page(limit=1).total == 2


def test_failed_write_rolls_back_and_session_is_reusable(service):
    service.create(Sample(name="duplicate"))
    with pytest.raises(DatabaseOperationError, match="constraint"):
        service.create(Sample(name="duplicate"))
    service.create(Sample(name="other"))
    assert service.page().total == 2


def test_missing_record_and_pagination_bounds(service):
    with pytest.raises(EntityNotFound):
        service.get(uuid4())
    with pytest.raises(EntityNotFound):
        service.update(uuid4(), lambda item: setattr(item, "name", "unused"))
    with pytest.raises(ValueError):
        service.page(limit=0)
    with pytest.raises(ValueError):
        service.page(offset=-1)


class OtherSample(SampleBase):
    __tablename__ = "other_samples"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(80), unique=True)


def test_shared_transaction_commits_and_rolls_back(service):
    with database_transaction(service.sessions) as session:
        Repository(session, Sample).add(Sample(name="first"))
        Repository(session, OtherSample).add(OtherSample(name="second"))
    assert service.page().total == 1
    other = DatabaseService(service.sessions, OtherSample)
    assert other.page().total == 1

    with pytest.raises(DatabaseOperationError, match="constraint"):
        with database_transaction(service.sessions) as session:
            Repository(session, Sample).add(Sample(name="rolled back"))
            Repository(session, OtherSample).add(OtherSample(name="second"))
    assert service.page().total == 1
    assert other.page().total == 1


def test_shared_transaction_rolls_back_on_application_error(service):
    with pytest.raises(ValueError, match="cancel"):
        with database_transaction(service.sessions) as session:
            Repository(session, Sample).add(Sample(name="rolled back"))
            raise ValueError("cancel")
    assert service.page().total == 0

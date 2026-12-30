"""Exercise internal transaction boundaries without external services."""

import logging
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import String, Uuid, create_engine
from sqlalchemy.exc import IntegrityError, ProgrammingError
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


def test_transaction_logs_safe_postgres_diagnostics_without_sensitive_values(service, caplog):
    class UndefinedColumn(Exception):
        sqlstate = "42703"
        diag = SimpleNamespace(
            constraint_name="uq_users_email",
            table_name="users",
            column_name="password_hash",
            message_detail="Key (email)=(secret-user@example.com) already exists.",
        )

    orig = UndefinedColumn("sensitive-token-value")
    exc = ProgrammingError(
        "SELECT users.password_hash FROM users WHERE email = %(email)s",
        {"email": "secret-user@example.com", "password": "SuperSecretPassword!"},
        orig,
    )

    with (
        caplog.at_level(logging.ERROR, logger="app.services.database"),
        pytest.raises(DatabaseOperationError, match="Database operation failed."),
    ):
        with database_transaction(service.sessions):
            raise exc

    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert "error_type=ProgrammingError" in message
    assert "driver_error_type=UndefinedColumn" in message
    assert "sqlstate=42703" in message
    assert "constraint_name=uq_users_email" in message
    assert "table_name=users" in message
    assert "column_name=password_hash" in message
    assert "secret-user@example.com" not in message
    assert "SuperSecretPassword!" not in message
    assert "sensitive-token-value" not in message
    assert "SELECT users.password_hash" not in message


def test_integrity_error_logs_type_and_hides_original_chain(service, caplog):
    class UniqueViolation(Exception):
        sqlstate = "23505"
        diag = SimpleNamespace(
            constraint_name="uq_samples_name",
            table_name="samples",
            column_name="name",
        )

    orig = UniqueViolation("Key (name)=(secret) already exists.")
    exc = IntegrityError("INSERT INTO samples", {"name": "secret"}, orig)

    with (
        caplog.at_level(logging.ERROR, logger="app.services.database"),
        pytest.raises(DatabaseOperationError, match="Database constraint failed.") as raised,
    ):
        with database_transaction(service.sessions):
            raise exc

    assert raised.value.__cause__ is None
    assert raised.value.__suppress_context__ is True
    message = caplog.records[0].getMessage()
    assert "error_type=IntegrityError" in message
    assert "driver_error_type=UniqueViolation" in message
    assert "sqlstate=23505" in message
    assert "constraint_name=uq_samples_name" in message
    assert "table_name=samples" in message
    assert "column_name=name" in message
    assert "secret" not in message
    assert "INSERT INTO samples" not in message


def test_transaction_handles_sqlalchemy_error_without_orig(service, caplog):
    from sqlalchemy.exc import SQLAlchemyError

    with (
        caplog.at_level(logging.ERROR, logger="app.services.database"),
        pytest.raises(DatabaseOperationError, match="Database operation failed."),
    ):
        with database_transaction(service.sessions):
            raise SQLAlchemyError("raw internal detail")

    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert "error_type=SQLAlchemyError" in message
    assert "raw internal detail" not in message


def test_transaction_logs_operation_step_and_diag_sqlstate(service, caplog):
    from sqlalchemy.exc import OperationalError

    class DriverOperationalError(Exception):
        sqlstate = None
        diag = SimpleNamespace(
            sqlstate="42501",
            severity_nonlocalized="ERROR",
            schema_name="public",
            table_name="audit_logs",
            column_name=None,
            constraint_name=None,
            datatype_name=None,
            message_primary="permission denied for table audit_logs",
            message_detail="sensitive-detail@example.com",
        )

    exc = OperationalError(
        "INSERT INTO audit_logs (id, user_id) VALUES (%(id)s, %(user_id)s)",
        {"user_id": "secret-user-id"},
        DriverOperationalError("permission denied for table audit_logs"),
    )
    exc.connection_invalidated = True
    stage = {"step": "user_lookup"}

    with (
        caplog.at_level(logging.ERROR, logger="app.services.database"),
        pytest.raises(DatabaseOperationError, match="Database operation failed."),
    ):
        with database_transaction(service.sessions, operation="auth.login", stage=stage):
            stage["step"] = "audit_insert"
            raise exc

    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert "operation=auth.login" in message
    assert "step=audit_insert" in message
    assert "error_type=OperationalError" in message
    assert "connection_invalidated=true" in message
    assert "driver_error_type=DriverOperationalError" in message
    assert "sqlstate=42501" in message
    assert "severity_nonlocalized=ERROR" in message
    assert "schema_name=public" in message
    assert "table_name=audit_logs" in message
    assert "sensitive-detail@example.com" not in message
    assert "secret-user-id" not in message
    assert "INSERT INTO audit_logs" not in message
    assert "permission denied" not in message


def test_login_user_reports_failing_stage_without_leaking_credentials(service, caplog):
    from sqlalchemy.exc import OperationalError

    from app.core.config import Settings
    from app.core.security import hash_password
    from app.models.auth import UserSession
    from app.models.documents import User
    from app.models.operations import AuditLog
    from app.schemas.auth import LoginRequest
    from app.services.auth import login_user

    SampleBase.metadata.drop_all(service.sessions.kw["bind"])
    engine = service.sessions.kw["bind"]
    User.__table__.create(engine)
    # Create audit_logs with SQLite-compatible types so this test never relies on
    # global compiler hooks registered by other test modules.
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """
            CREATE TABLE audit_logs (
                id CHAR(32) NOT NULL PRIMARY KEY,
                user_id CHAR(32) REFERENCES users (id),
                entity_type VARCHAR(64) NOT NULL,
                entity_id CHAR(32),
                action VARCHAR(64) NOT NULL,
                metadata JSON DEFAULT '{}' NOT NULL,
                occurred_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL
            )
            """
        )
    UserSession.__table__.create(engine)

    with service.sessions.begin() as session:
        session.add(
            User(
                email="alice@example.com",
                password_hash=hash_password("CorrectHorseBatteryStaple!"),
                is_active=True,
            )
        )

    def fail_add(self, instance, *args, **kwargs):
        if isinstance(instance, AuditLog):
            raise OperationalError("INSERT INTO audit_logs", {"secret": "pw"}, Exception("boom"))
        return orig_add(self, instance, *args, **kwargs)

    from sqlalchemy.orm import Session

    orig_add = Session.add
    try:
        Session.add = fail_add  # type: ignore[method-assign]
        with (
            caplog.at_level(logging.ERROR, logger="app.services.database"),
            pytest.raises(DatabaseOperationError, match="Database operation failed."),
        ):
            login_user(
                service.sessions,
                LoginRequest(email="alice@example.com", password="CorrectHorseBatteryStaple!"),
                Settings(environment="test"),
            )
    finally:
        Session.add = orig_add  # type: ignore[method-assign]

    assert len(caplog.records) == 1
    message = caplog.records[0].getMessage()
    assert "operation=auth.login" in message
    assert "step=audit_insert" in message
    assert "error_type=OperationalError" in message
    assert "alice@example.com" not in message
    assert "CorrectHorseBatteryStaple!" not in message
    assert "boom" not in message

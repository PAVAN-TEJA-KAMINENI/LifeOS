"""Compare the initial migration with the current mappings without a server."""

from io import StringIO
from pathlib import Path
from runpy import run_path
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint
from sqlalchemy.dialects import postgresql

from app.models import Base


def table_signature(table):
    dialect = postgresql.dialect()
    columns = {
        column.name: (
            str(column.type.compile(dialect=dialect)),
            column.nullable,
            column.primary_key,
            str(column.server_default.arg) if column.server_default is not None else None,
        )
        for column in table.columns
    }
    constraints = set()
    for constraint in table.constraints:
        if isinstance(constraint, ForeignKeyConstraint):
            constraints.add(
                ("fk", tuple(element.target_fullname for element in constraint.elements))
            )
        elif isinstance(constraint, UniqueConstraint):
            constraints.add(("unique", tuple(column.name for column in constraint.columns)))
        elif isinstance(constraint, CheckConstraint):
            constraints.add(("check", str(constraint.name), str(constraint.sqltext)))
    return columns, constraints


def test_initial_migration_matches_mappings():
    path = Path(__file__).resolve().parents[1] / "alembic/versions/0001_domain_baseline.py"
    upgrade = run_path(str(path))["upgrade"]
    tables = {}
    indexes = {}
    create_table = Operations.create_table
    create_index = Operations.create_index

    def record_table(self, name, *args, **kwargs):
        table = create_table(self, name, *args, **kwargs)
        tables[name] = table_signature(table)
        return table

    def record_index(self, name, table_name, columns, *args, **kwargs):
        indexes[(table_name, name)] = (
            tuple(columns),
            bool(kwargs.get("unique", False)),
            str(kwargs.get("postgresql_where")),
        )
        return create_index(self, name, table_name, columns, *args, **kwargs)

    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": StringIO()}
    )
    with (
        patch.object(Operations, "create_table", record_table),
        patch.object(Operations, "create_index", record_index),
        Operations.context(context),
    ):
        upgrade()

    # Compare the immutable baseline with the corresponding pre-follow-up projection.
    expected_tables = {name: table_signature(table) for name, table in Base.metadata.tables.items()}
    for auth_table in ("oauth_accounts", "user_sessions", "oauth_states"):
        expected_tables.pop(auth_table)
    user_columns, _ = expected_tables["users"]
    user_columns.pop("password_hash")
    user_columns.pop("email_verified_at")
    columns, constraints = expected_tables["extraction_runs"]
    columns.pop("source_document_file_id")
    constraints.remove(("fk", ("document_files.document_id", "document_files.id")))
    columns, constraints = expected_tables["obligations"]
    columns.pop("occurrence_date")
    constraints.remove(
        (
            "check",
            "ck_obligations_occurrence_schedule_pair",
            "(schedule_id IS NULL) = (occurrence_date IS NULL)",
        )
    )
    _, constraints = expected_tables["evidence"]
    constraints.remove(
        next(c for c in constraints if c[0] == "check" and c[1] == "ck_evidence_representation")
    )
    constraints.add(
        (
            "check",
            "ck_evidence_content",
            "document_file_id IS NOT NULL OR storage_key IS NOT NULL OR note IS NOT NULL",
        )
    )
    _, constraints = expected_tables["document_files"]
    constraints.remove(("unique", ("document_id", "id")))
    assert tables == expected_tables
    expected_indexes = {
        (name, index.name): (
            tuple(column.name for column in index.columns),
            bool(index.unique),
            str(index.dialect_options["postgresql"]["where"]),
        )
        for name, table in Base.metadata.tables.items()
        for index in table.indexes
        if name not in {"oauth_accounts", "user_sessions", "oauth_states"}
        and index.name
        not in {"ix_extraction_runs_source_document_file_id", "uq_obligations_current_occurrence"}
    }
    assert indexes == expected_indexes


def test_provenance_revision_offline_sql():
    path = Path(__file__).resolve().parents[1] / "alembic/versions/0002_extraction_provenance.py"
    revision = run_path(str(path))
    assert revision["down_revision"] == "0001_domain_baseline"
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": output}
    )
    with Operations.context(context):
        revision["upgrade"]()
        upgrade = output.getvalue()
        output.seek(0)
        output.truncate()
        revision["downgrade"]()
    downgrade = output.getvalue()
    assert "UNIQUE (document_id, id)" in upgrade
    assert "FOREIGN KEY(document_id, source_document_file_id)" in upgrade
    assert "REFERENCES document_files (document_id, id)" in upgrade
    assert "DROP COLUMN source_document_file_id" in downgrade


def test_domain_constraints_revision_offline_sql():
    path = Path(__file__).resolve().parents[1] / "alembic/versions/0003_m1_domain_constraints.py"
    revision = run_path(str(path))
    assert revision["down_revision"] == "0002_extraction_provenance"
    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": output}
    )
    with Operations.context(context):
        revision["upgrade"]()
        upgrade = output.getvalue()
        output.seek(0)
        output.truncate()
        revision["downgrade"]()
    downgrade = output.getvalue()
    assert "ADD COLUMN occurrence_date DATE" in upgrade
    assert "uq_obligations_current_occurrence" in upgrade
    assert "ck_evidence_representation" in upgrade
    assert "DROP COLUMN occurrence_date" in downgrade
    assert "ck_evidence_content" in downgrade


def test_domain_revision_matches_model_constraints():
    path = Path(__file__).resolve().parents[1] / "alembic/versions/0003_m1_domain_constraints.py"
    revision = run_path(str(path))
    checks = {}
    indexes = {}
    columns = {}
    create_check = Operations.create_check_constraint
    create_index = Operations.create_index
    add_column = Operations.add_column

    def record_check(self, name, table, condition, *args, **kwargs):
        checks[(table, str(name))] = " ".join(str(condition).split())
        return create_check(self, name, table, condition, *args, **kwargs)

    def record_index(self, name, table, fields, *args, **kwargs):
        indexes[(table, str(name))] = (
            tuple(fields),
            bool(kwargs.get("unique", False)),
            str(kwargs.get("postgresql_where")),
        )
        return create_index(self, name, table, fields, *args, **kwargs)

    def record_column(self, table, column, *args, **kwargs):
        columns[(table, column.name)] = (str(column.type), column.nullable)
        return add_column(self, table, column, *args, **kwargs)

    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": StringIO()}
    )
    with (
        patch.object(Operations, "create_check_constraint", record_check),
        patch.object(Operations, "create_index", record_index),
        patch.object(Operations, "add_column", record_column),
        Operations.context(context),
    ):
        revision["upgrade"]()

    expected_checks = {}
    for table_name, name in (
        ("obligations", "ck_obligations_occurrence_schedule_pair"),
        ("evidence", "ck_evidence_representation"),
    ):
        table = Base.metadata.tables[table_name]
        constraint = next(c for c in table.constraints if c.name == name)
        expected_checks[(table_name, name)] = " ".join(str(constraint.sqltext).split())
    assert checks == expected_checks
    index = next(
        i
        for i in Base.metadata.tables["obligations"].indexes
        if i.name == "uq_obligations_current_occurrence"
    )
    assert indexes == {
        ("obligations", index.name): (
            tuple(c.name for c in index.columns),
            index.unique,
            str(index.dialect_options["postgresql"]["where"]),
        )
    }
    column = Base.metadata.tables["obligations"].c.occurrence_date
    assert columns == {("obligations", column.name): (str(column.type), column.nullable)}


def test_auth_migration_matches_mappings():
    path = Path(__file__).resolve().parents[1] / "alembic/versions/0004_auth_and_sessions.py"
    revision = run_path(str(path))
    assert revision["down_revision"] == "0003_m1_domain_constraints"
    tables = {}
    indexes = {}
    added_columns = {}
    create_table = Operations.create_table
    create_index = Operations.create_index
    add_column = Operations.add_column

    def record_table(self, name, *args, **kwargs):
        table = create_table(self, name, *args, **kwargs)
        tables[name] = table_signature(table)
        return table

    def record_index(self, name, table_name, columns, *args, **kwargs):
        indexes[(table_name, name)] = (
            tuple(columns),
            bool(kwargs.get("unique", False)),
        )
        return create_index(self, name, table_name, columns, *args, **kwargs)

    def record_column(self, table_name, column, *args, **kwargs):
        added_columns[(table_name, column.name)] = (str(column.type), column.nullable)
        return add_column(self, table_name, column, *args, **kwargs)

    output = StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql", opts={"as_sql": True, "output_buffer": output}
    )
    with (
        patch.object(Operations, "create_table", record_table),
        patch.object(Operations, "create_index", record_index),
        patch.object(Operations, "add_column", record_column),
        Operations.context(context),
    ):
        revision["upgrade"]()
    upgrade_sql = output.getvalue()
    output.seek(0)
    output.truncate()
    with Operations.context(context):
        revision["downgrade"]()
    downgrade_sql = output.getvalue()

    auth_tables = ("oauth_accounts", "user_sessions", "oauth_states")
    expected_tables = {name: table_signature(Base.metadata.tables[name]) for name in auth_tables}
    assert tables == expected_tables
    expected_indexes = {
        (name, index.name): (tuple(c.name for c in index.columns), bool(index.unique))
        for name in auth_tables
        for index in Base.metadata.tables[name].indexes
    }
    assert indexes == expected_indexes
    assert added_columns == {
        ("users", "password_hash"): (
            str(Base.metadata.tables["users"].c.password_hash.type),
            True,
        ),
        ("users", "email_verified_at"): (
            str(Base.metadata.tables["users"].c.email_verified_at.type),
            True,
        ),
    }
    assert "CREATE TABLE oauth_accounts" in upgrade_sql
    assert "CREATE TABLE user_sessions" in upgrade_sql
    assert "CREATE TABLE oauth_states" in upgrade_sql
    assert "DROP TABLE oauth_states" in downgrade_sql
    assert "DROP COLUMN password_hash" in downgrade_sql

# LifeOS backend

## Prerequisites

Use Python 3.12 and uv. See https://docs.astral.sh/uv/getting-started/installation/ for uv installation. The project uses the installed Python 3.12 interpreter and a local .venv.

## Install

From the repository root:

~~~powershell
Set-Location backend
uv sync --locked
~~~

The lockfile records the resolved dependencies. Use uv lock when deliberately updating dependencies, then review the changes.

## Run

~~~powershell
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
~~~

Open http://127.0.0.1:8000/docs for the interactive API reference.

## Health endpoints

- GET /health/live returns 200 with {"status":"live"} when the process responds.
- GET /health/ready returns 200 with {"status":"ready"} after application initialization. Before initialization it returns 503 with an error object containing code, message, and details. The separate database check is described below.

## Configuration

Environment variables use the LIFEOS_ prefix. Defaults are LIFEOS_APP_NAME=LifeOS, LIFEOS_ENVIRONMENT=development, LIFEOS_DEBUG=false. Environment accepts development, test, or production. Health routes remain at /health.

## Quality checks

~~~powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
~~~

Tests run locally without PostgreSQL, Docker, or external services.

## PostgreSQL development (M1.1)

Install a native PostgreSQL 17 server using the [Windows installer](https://www.postgresql.org/download/windows/). PostgreSQL 17 is the recommended local development version for this milestone. The installer can include command-line tools. Use the Windows Services application to start the PostgreSQL service if it is stopped.

If the tools are not on PATH, use their full paths from the PostgreSQL installation's bin directory. Check that the server is responding, then create the development database if it does not already exist.

~~~powershell
pg_isready --host localhost --port 5432
createdb --host localhost --port 5432 lifeos_dev
~~~

These commands use the PostgreSQL client's default database user. If your installation uses a different user, supply the appropriate `--username` option. Do not recreate an existing database.

Configure the `LIFEOS_DATABASE_URL` application setting in the process environment before starting the backend. The expected SQLAlchemy URL uses the `postgresql+psycopg` driver and identifies the server, port and development database. The setting is optional until a database operation is requested.

From the repository root, run the standalone connectivity check.

~~~powershell
Set-Location backend
uv sync --locked
uv run --locked python -m app.db_check
~~~

The command executes SELECT 1. Exit code 0 means the query succeeded, 1 means the connection failed, and 2 means the database configuration is missing or invalid. It does not create tables or run migrations.

Start the API as usual with `uv run --locked uvicorn app.main:app --reload`. The existing health endpoints retain their M0 behavior. Database readiness is checked separately by the command above.

### Troubleshooting

- If a command is not recognized, locate the PostgreSQL bin directory and run the tool from there.
- If pg_isready reports no response, check the Windows service state and the configured host and port.
- If the connectivity command fails, confirm that the target database exists and that the configured connection settings match the local server.
- If the driver is unavailable, run `uv sync --locked` from backend/.


## M1 database foundation status

The current mappings and revision cover the non-authentication domain tables. Internal generic repositories and transaction services support create, read, update and filtered pagination. They do not enforce access boundaries. Identity provider and session tables and cross-user integrity enforcement remain incomplete. No CRUD routes are exposed. Do not treat the current revision as the complete M1 schema or use it for production data.

Alembic reads the application's database configuration for online migrations. Offline SQL generation does not require a server.

~~~powershell
uv run --locked alembic upgrade head --sql
uv run --locked alembic downgrade 0001_domain_baseline:base --sql
~~~

For an actual migration round trip, use a dedicated PostgreSQL test database and configure the application connection setting for that database. The opt-in test creates a temporary schema in a transaction and rolls the transaction back.

~~~powershell
uv run --locked pytest --run-postgres tests/test_postgres_migrations.py tests/test_postgres_repository.py
~~~

The normal test suite skips the PostgreSQL test when the option is absent. A database user running the opt-in test needs permission to create a schema in the test database.

Internal services expect a session factory configured with expire_on_commit=False. Each operation owns a transaction and rolls back on failure. Pagination accepts SQLAlchemy filter expressions and limits of 1 to 100. Returned objects are detached; load any required relationships within the transaction. These services are not suitable for direct public exposure.

### M1 verification

From backend/, run the server-independent migration comparison and the normal
quality suite:

~~~powershell
uv run --locked pytest tests/test_migration_metadata.py
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
~~~

For live verification, an authorized operator must provide a dedicated clean
PostgreSQL test database using the approved local configuration. Then run:

~~~powershell
uv run --locked pytest --run-postgres tests/test_postgres_migrations.py tests/test_postgres_repository.py
~~~

These tests create a temporary schema inside a transaction and roll it back.
The database user needs permission to create a schema. The normal suite skips
these tests without --run-postgres. An offline SQL generation pass does not
verify a live migration. CI PostgreSQL provisioning remains pending authorized
configuration review.

### Follow-up revision and test isolation

Revision 0002_extraction_provenance adds an optional source file reference.
Apply it to the intended development database with:

~~~powershell
uv run --locked alembic upgrade head
~~~

The live test fixture accepts only a database named lifeos_test. It creates
and rolls back a temporary schema. Use the approved local connection setup for
that dedicated database before running:

~~~powershell
uv run --locked pytest --run-postgres tests/test_postgres_migrations.py tests/test_postgres_repository.py
~~~

The migration test performs upgrade, downgrade and upgrade in the temporary
schema. Downgrading 0002 drops source references; preserve them before any
real downgrade. The default suite skips live tests.

### Revision 0003

The migration chain is 0001_domain_baseline, 0002_extraction_provenance,
then 0003_m1_domain_constraints. The development database may still be at
0001; inspect its revision before planning an upgrade. No migration is applied
by the diagnostic or test commands.

Revision 0003 adds occurrence identity and evidence representation checks.
It does not backfill dates. Reconcile incompatible historical records before
upgrading. Downgrading removes occurrence dates and restores the broad evidence
check. Preserve occurrence information before any real downgrade.

For live verification against the dedicated lifeos_test database, run:

~~~powershell
uv run --locked pytest --run-postgres tests/test_postgres_migrations.py tests/test_postgres_repository.py tests/test_postgres_domain_constraints.py
~~~

## Document metadata schemas

`app.schemas.documents` defines internal metadata update and document/version
response shapes. These schemas do not expose routes or implement file storage.
Run `uv run --locked pytest tests/test_document_schemas.py` for their offline tests.

`app.services.document_versions` appends supplied version metadata in one
transaction, preserving earlier versions and switching the current version.
PostgreSQL serializes allocation with a document row lock. The caller is
responsible for establishing access and handling file bytes. The service is not
an API endpoint. Offline persistence tests run with
`uv run --locked pytest tests/test_document_versions.py`.

## Internal domain helpers

`app.services.recurrence` calculates daily, weekly, monthly, quarterly and yearly
occurrences from the original anchor. Month-end dates clamp to the last day
of the target month without changing the anchor. Custom rules are not supported.

`app.services.action_dependencies` checks whether a proposed edge would introduce
a dependency cycle. Persistence callers must coordinate concurrent changes.

`app.services.extraction_rules` suggests explicitly labelled ISO due dates and
currency amounts from already extracted text, retaining character offsets for
review. It does not parse PDFs, perform OCR, or persist suggestions.

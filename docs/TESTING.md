# Testing and quality gates

## Local checks

Use Python 3.12.10, uv 0.11.16, Node.js 24, and pnpm 11.25.0. From the repository root, run the backend checks in PowerShell.

```powershell
Set-Location backend
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
```

Then run the frontend checks.

```powershell
Set-Location ../frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm format:check
pnpm build
```

Backend tests cover application configuration, health responses, database mappings, migration metadata and internal repository operations. The default suite does not require PostgreSQL and skips the two live PostgreSQL tests. Frontend tests use mocked HTTP responses.

## Integration

Start the backend on port 8000 and the frontend on port 5173 as described in the root README. The dashboard reports the result of GET /health/live through Vite's /health proxy. Stop the backend and refresh the dashboard to see the unavailable state.

The CI integration job starts both processes and checks the JSON response through the proxy. It runs after the independent backend and frontend jobs pass.

## GitHub Actions

The CI workflow runs on pushes to main and pull requests targeting main. Backend checks use uv.lock and frontend checks use pnpm-lock.yaml. Dependency caches are keyed to the lockfiles. The integration job runs on a fresh runner.

Open the failed job and step in the Actions tab. Reproduce the displayed command in the corresponding directory using the versions above. A lockfile failure usually means the manifest and lockfile differ. A formatting failure identifies files to format. For integration failures, inspect the API and Vite logs in the step output and confirm ports 8000 and 5173 are available locally.

## Later checks

PostgreSQL integration and migration tests are available as opt-in checks. With a dedicated clean PostgreSQL test database provided through the approved local configuration, run from backend/:

~~~powershell
uv run --locked pytest --run-postgres tests/test_postgres_migrations.py tests/test_postgres_repository.py
~~~

The migration test upgrades and downgrades a temporary schema inside a transaction. The repository test checks constraints and rollback. The CI backend job checks offline migration SQL. Live PostgreSQL verification in CI remains pending service provisioning and an actual successful workflow run. Offline SQL generation does not verify execution against PostgreSQL.

## Completion record

Record the commands run, results, limitations, and manual acceptance scenarios for each task. A passing test suite alone does not establish completion of a product feature.

## M1 follow-up verification

The PostgreSQL tests require the selected database name to be exactly
lifeos_test. They create a unique schema within a transaction and roll it back.
The migration test checks the mapped schema after upgrade and performs a
downgrade and second upgrade. The repository test covers constraints, source-file
provenance and shared transaction rollback.

From backend/:

~~~powershell
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
uv run --locked pytest tests/test_migration_metadata.py
uv run --locked pytest --run-postgres tests/test_postgres_migrations.py tests/test_postgres_repository.py
uv run --locked alembic upgrade head --sql
uv run --locked alembic downgrade head:0001_domain_baseline --sql
~~~

The default suite skips live PostgreSQL tests. Offline SQL checks do not prove
live execution. Record local live results separately from GitHub Actions results.

## Revision 0003 verification

The PostgreSQL domain tests cover occurrence pairing, uniqueness, historical
versions, due-date edits, evidence representations and rollback preservation.
Run from backend/ with the dedicated lifeos_test connection configured:

~~~powershell
uv run --locked pytest --run-postgres tests/test_postgres_migrations.py tests/test_postgres_repository.py tests/test_postgres_domain_constraints.py
~~~

The fixture checks the database name before creating a temporary schema.
The migration round-trip test includes 0003 to 0002 and back. The default
pytest suite skips live PostgreSQL tests.

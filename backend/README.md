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
- GET /health/ready returns 200 with {"status":"ready"} after application initialization. Before initialization it returns 503 with an error object containing code, message, and details. Database readiness belongs to M1.

## Configuration

Environment variables use the LIFEOS_ prefix. Defaults are LIFEOS_APP_NAME=LifeOS, LIFEOS_ENVIRONMENT=development, LIFEOS_DEBUG=false.. Environment accepts development, test, or production. Health routes remain at /health.

## Quality checks

~~~powershell
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
~~~

Tests run locally without PostgreSQL, Docker, or external services.

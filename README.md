# LifeOS

LifeOS is a personal life administration system that connects documents, assets, obligations, actions, reminders, and evidence of completion.

## Project status

The M0 foundation includes a FastAPI health API and a responsive React workspace shell. Account forms and domain records are previews. Database integration and product workflows belong to later milestones.

## Prerequisites

- Python 3.12.10 and uv 0.11.16
- Node.js 24 and pnpm 11.25.0
- Git

CI uses Node.js 24.22.3. The frontend records the Node major in frontend/.nvmrc and the pnpm version in frontend/package.json. See the [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/) for installation options.

## Start locally

From the repository root, open two PowerShell terminals.

Backend

```powershell
Set-Location backend
uv sync --locked
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend

```powershell
Set-Location frontend
pnpm install --frozen-lockfile
pnpm dev
```

Open http://127.0.0.1:5173/ for the workspace and http://127.0.0.1:8000/docs for the API reference. Vite proxies /health to the backend. The dashboard shows an unavailable state if the backend is stopped.

## Quality checks

Run these commands from the repository root.

```powershell
Set-Location backend
uv sync --locked
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest
Set-Location ../frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm typecheck
pnpm test
pnpm format:check
pnpm build
```

## CI

GitHub Actions runs backend and frontend checks on pushes to main and pull requests targeting main. A subsequent integration job starts the local processes and checks the health endpoint through Vite. See [testing](docs/TESTING.md) for failure diagnosis.

## Reference material

The finalized architecture specification is the primary product reference. See [reference information](docs/reference/README.md).

- [Product requirements](docs/PRD.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database design](docs/DATABASE.md)
- [API inventory](docs/API.md)
- [Roadmap](docs/ROADMAP.md)
- [Decisions](docs/DECISIONS.md)
- [Testing](docs/TESTING.md)
- [Engineering instructions](AGENTS.md)

The backend lives in backend/, the frontend in frontend/, and engineering documentation in docs/.

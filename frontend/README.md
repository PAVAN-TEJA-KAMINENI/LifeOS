# LifeOS frontend

## Prerequisites

Use Node.js 24 and pnpm 11.25.0. The Node major is recorded in .nvmrc and the pnpm version in package.json.

## Install

From frontend/, run `pnpm install --frozen-lockfile`.

## Development

Start the backend from backend/ with `uv run --locked uvicorn app.main:app --reload`. Then run `pnpm dev` from frontend/ and open the address printed by Vite. The development server proxies /health to http://127.0.0.1:8000.

## Build and checks

Run `pnpm build`, `pnpm lint`, `pnpm typecheck`, and `pnpm test` from frontend/. Run `pnpm format:check` to check formatting.

## Environment

VITE_API_BASE_URL is optional. Leave it empty to use relative URLs and the development proxy. Set it to the API origin when using a separately configured deployment. Vite reads environment settings at startup. See .env.example.

## Structure

- src/app holds route navigation definitions.
- src/components contains shared visual components.
- src/features contains explicitly labelled demonstration records.
- src/layouts contains the responsive workspace shell.
- src/pages contains dashboard, collection, account preview and utility pages.
- src/services contains the typed API client and health service.
- src/styles contains shared design tokens.
- src/types contains API types.
- src/test contains test utilities and tests.

Account forms and collection records are previews. No authentication or domain operations are implemented.

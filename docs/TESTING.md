# Testing and quality gates

## M0 checks

The backend will use pytest and HTTPX for health endpoint tests, Ruff for linting and formatting, and mypy for application type checking. The frontend will use Vitest and React Testing Library for the shell and its loading, success, and error states. ESLint, Prettier, and strict TypeScript checks will run alongside a production build.

M0 CI should install from lockfiles and run these checks without PostgreSQL or Docker. Commands will be recorded in the README after the applications and scripts exist.

## Later checks

The baseline calls for unit tests of domain calculations and transitions, PostgreSQL integration and migration tests, document processing tests, concurrency tests for jobs and schedules, frontend component tests, and an end-to-end product journey.

Ownership and authentication requirements need independent review and verification before real personal data is used. No such verification has been performed in M0.1.

## Completion record

For each task, record the checks run, results, limitations, and any manual acceptance scenario. A passing test suite alone does not establish completion of a product feature.

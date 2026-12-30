# Roadmap

## M0 — Development foundation

Establish a reproducible repository, toolchains, quality checks, CI skeleton, health endpoint, and React shell. No product features are included.

| Task | Deliverable | State |
| --- | --- | --- |
| M0.1 | Repository and documentation foundation | Prepared for review |
| M0.2 | Python toolchain and minimal backend health endpoints | Pending approval |
| M0.3 | React and TypeScript shell with backend connection status | Pending approval |
| M0.4 | Automated checks and CI workflow | Pending approval |
| M0.5 | Clean setup verification and M0 completion review | Pending approval |

The task split is a working proposal within the approved M0 scope. Each task remains subject to review before work begins.

## Later milestones

| Milestone | Scope | State |
| --- | --- | --- |
| M1 | PostgreSQL, SQLAlchemy, Alembic revisions 0001–0004 and database foundation | Implemented (live PostgreSQL verification pending configured `lifeos_test`) |
| M2 | Argon2id auth, HttpOnly cookie sessions, CSRF, Google OIDC scaffolding, private local storage, document upload/versioning/metadata/download | Implemented (Google OIDC token exchange & live PostgreSQL tests pending credentials/review) |
| M3 | Deterministic extraction workflow, provenance, field review, pending obligation suggestions | Implemented for `text/plain` (PDF/OCR adapters pending licensing/deployment decision) |
| M4 | Assets CRUD, pagination, filters, and document linking | Implemented |
| M5 | Obligations, suggestion approval, cancellation, supersession, and recurring schedule generation with month-end clamping | Implemented (`custom` frequency deferred) |
| M6 | Action ordering, completion, skipping, cycle-checked dependencies, durable job worker, reminder scheduling and in-app delivery | Implemented |
| M7 | Evidence representations, immutable verification history, and notifications read state | Implemented (external email deferred outside P0) |
| M8 | Real dashboard summaries, audit activity history, baseline search, operational docs | Implemented |

Complete and review each milestone before expanding scope. P1 and P2 are deferred until P0 is useful and reliable.

## M1 domain schema and later workflows

M1 defines occurrence identity and evidence representation. Recurrence
generation and supersession workflows belong to M5.2, dependency validation to
M5.4, job infrastructure to M6.1, reminders to M6, and evidence workflows to
M7. Identity work remains in M2. Cross-user integrity remains separately reviewed.

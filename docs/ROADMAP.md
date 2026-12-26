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

| Milestone | Scope |
| --- | --- |
| M1 | PostgreSQL, SQLAlchemy, Alembic and database foundation; identity and cross-user integrity remain outstanding |
| M2 | Identity work remains separately scheduled; document storage, versions, upload, listing, detail, and download |
| M3 | PDF extraction, OCR, classification, fields, and review |
| M4 | Assets and document relationships |
| M5 | Obligations, suggestions, review, recurring schedules, and dependency validation (M5.4) |
| M6 | Actions, background-job infrastructure (M6.1), and reminder scheduling and delivery |
| M7 | Evidence, verification history, and in-app notifications |
| M8 | Dashboard, baseline search, audit, release documentation, and deployment readiness |

Complete and review each milestone before expanding scope. P1 and P2 are deferred until P0 is useful and reliable.

## M1 domain schema and later workflows

M1 defines occurrence identity and evidence representation. Recurrence
generation and supersession workflows belong to M5.2, dependency validation to
M5.4, job infrastructure to M6.1, reminders to M6, and evidence workflows to
M7. Identity work remains in M2. Cross-user integrity remains separately reviewed.

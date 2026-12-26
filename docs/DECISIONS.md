# Architecture decisions

## Adopted in the baseline

| ID | Decision | Consequence |
| --- | --- | --- |
| ADR-001 | Modular monolith | One backend with explicit module boundaries and a separate worker process. |
| ADR-002 | PostgreSQL source of truth | Core records, schedules, reminders, jobs, and audit metadata share the database. |
| ADR-003 | Synchronous SQLAlchemy 2 | Explicit transaction handling. |
| ADR-004 | Storage abstraction | Local development storage can be replaced by object storage later. |
| ADR-005 | Human approval | Extraction creates suggestions for review. |
| ADR-006 | Separate status, progress, and time | Due-soon and overdue are derived. |
| ADR-007 | Schedule as rule | Each recurring occurrence is a separate obligation. |
| ADR-008 | Google OIDC | Google sign-in is part of P0. |
| ADR-009 | PostgreSQL job queue | A separate worker handles durable jobs and retries. |
| ADR-010 | In-app notifications first | Email is optional and deferred. |
| ADR-011 | No mandatory LLM | Start with deterministic rules and local processing. |
| ADR-012 | Explicit money and time types | Decimal money, date-only deadlines, UTC instants, and IANA timezones. |

## M0 proposals

| Topic | Proposal | State |
| --- | --- | --- |
| Python | Python 3.12 and uv with a committed lockfile | Proposed for M0 |
| JavaScript | Node.js 24 and pnpm with a committed lockfile | Proposed for M0 |
| Styling | CSS Modules and a small shared stylesheet | Proposed for M0 |
| Development | Native Windows processes initially | Proposed for M0 |
| CI | GitHub Actions for the GitHub-hosted repository | Proposed for M0 |
| Readiness | Application initialization in M0, database readiness in M1 | Proposed for M0 |

## Decisions to revisit

- Associate extraction runs with the exact input file version before M3.
- Define recurrence month-end behavior, custom frequencies, and occurrence uniqueness before M5.
- Clarify evidence storage representations before M6.
- Specify notification deduplication constraints before M7.
- Review the PyMuPDF licensing fit before M3.
- Confirm production hosting, object storage, email provider, and optional model policy when those decisions become relevant.

Record the date, context, decision, and consequences for future changes. Baseline decisions require owner approval to change.

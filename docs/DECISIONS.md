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

- Define recurrence month-end behavior, custom frequencies, and occurrence uniqueness before M5.
- Clarify evidence storage representations before M6.
- Specify notification deduplication constraints before M7.
- Review the PyMuPDF licensing fit before M3.
- Confirm production hosting, object storage, email provider, and optional model policy when those decisions become relevant.

Record the date, context, decision, and consequences for future changes. Baseline decisions require owner approval to change.

## M1 follow-up

Implemented: retain the applied baseline and add revision
0002_extraction_provenance. A nullable source_document_file_id preserves existing
runs and records the exact file version when known. A composite foreign key
requires the file and run to share a document. Future extraction writers should
supply this value. Downgrade removes the recorded reference.

## Approved M1 domain constraints

Revision 0003 records occurrence identity independently of the editable due date.
A partial unique index excludes superseded versions and includes cancelled
occurrences. No successor uniqueness constraint is added.

Evidence uses document_file, uploaded and text representations. The existing
single-target rule and file reference remain in place.

Reminder and job key constraints remain unchanged. Dependency-cycle validation
belongs to M5.4. Additional status vocabularies require separate approval.

## Remaining-work implementation decisions (2026-12-30)

- **Auth packages:** Added free open-source `argon2-cffi` (Argon2id required by `SECURITY.md`) and `python-multipart` (FastAPI multipart uploads).
- **Revision 0004 (`0004_auth_and_sessions`):** Added nullable `users.password_hash` and `users.email_verified_at`, plus `oauth_accounts` (storing no Google access/refresh tokens), `user_sessions` (SHA-256 token digests only), and `oauth_states`.
- **Google OIDC:** Authorization-start and unlink routes are implemented with minimal `openid email profile` scopes and durable state/nonce rows. Callback token exchange returns `501` until owner-approved Google credentials and ID-token signature verification are provisioned.
- **PDF/OCR extraction:** Left `PyMuPDF` out pending AGPL licensing approval. Implemented `DefaultTextExtractor` with native UTF-8 `text/plain` extraction and structured `pdf_extractor_pending_decision` / `ocr_pending_decision` failures so the adapter can be swapped cleanly once approved.
- **Frontend state:** Kept zero new frontend dependencies (React Context + `apiClient` with `X-CSRF-Token` cookie forwarding + CSS Modules). TanStack Query, React Hook Form, and Zod remain optional future upgrades.
- **Email delivery:** External email reminders remain rejected (`422 channel_outside_p0`) per P0 scope; only `in_app` delivery is enabled.
- **Custom recurrence:** `custom` schedule frequency remains rejected pending a defined calendar contract.


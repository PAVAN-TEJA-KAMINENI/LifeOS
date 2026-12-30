# Database design

## Conventions

The baseline uses PostgreSQL, UUID primary keys, snake_case names, explicit foreign keys, SQLAlchemy 2 typed mappings, and Alembic migrations. Store instants as timezone-aware timestamps and date-only deadlines as DATE. User settings hold an IANA timezone. Store money as NUMERIC(14,2) with an ISO currency code. Use JSONB for flexible metadata, provenance, and preferences.

The baseline specifies Asia/Kolkata and en-IN as initial settings defaults. Confirm behavior for other locales as relevant features are implemented.

## Identity and settings

The baseline describes users, oauth_accounts, user_sessions, and user_settings. A user has one settings record and may have multiple identities and sessions. Detailed identity requirements remain in the original specification. These tables begin in M1.

## Documents and extraction

| Table | Main fields and relationships |
| --- | --- |
| documents | id, user_id, title, document_type, status, notes, created_at, updated_at |
| document_files | id, user_id, document_id, version_number, storage_key, original_filename, mime_type, size_bytes, sha256, is_current, uploaded_at |
| extraction_runs | id, user_id, document_id, status, extractor_version, started_at, finished_at, error_code, error_summary, created_at |
| extracted_fields | id, user_id, extraction_run_id, field_key, ordinal, raw_value, normalized_value, user_value, value_type, confidence, source_reference, review_status, timestamps |

File versions have a unique document and version number and at most one current version. A field key and ordinal are unique within a run. A run may reference its exact source file version through source_document_file_id. The composite foreign key requires the file to belong to the same document. Existing runs may have no recorded source.

## Assets and obligations

| Table | Main fields and relationships |
| --- | --- |
| assets | id, user_id, name, asset_type, description, attributes, status, timestamps |
| asset_documents | asset_id, document_id, user_id, relationship_type, created_at |
| obligation_suggestions | id, user_id, document_id, optional extraction_run_id, title, obligation_type, candidate_due_date, candidate_amount, currency, confidence, reason, source_reference, status, resolved_obligation_id, reviewed_at, timestamps |
| obligation_schedules | id, user_id, title, frequency, interval_count, anchor_date, next_due_date, end_date, timezone, is_active, timestamps |
| obligations | id, user_id, optional asset_id and schedule_id, title, description, obligation_type, status, progress_status, due_date, amount, currency, source_type, confidence, completed_at, supersedes_obligation_id, timestamps |
| obligation_documents | obligation_id, document_id, user_id, relationship_type, created_at |

The two link tables use composite primary keys. A schedule is a rule and each occurrence is a separate obligation. Administrative status and progress are stored separately. Due-soon and overdue are derived conditions. Revision 0003 adds occurrence_date and a unique index for non-superseded versions. The occurrence date is independent of due_date.

## Actions and verification

| Table | Main fields and relationships |
| --- | --- |
| actions | id, user_id, obligation_id, title, description, status, due_date, position, completed_at, timestamps |
| action_dependencies | action_id, depends_on_action_id, created_at |
| evidence | id, user_id, action_id or obligation_id, document_file_id, storage_key, evidence_type, note, created_at |
| verifications | id, user_id, action_id or obligation_id, optional evidence_id, status, note, verified_at, created_at |

Each evidence or verification row targets exactly one action or obligation. Verification decisions are retained as history. Indirect dependency-cycle validation belongs to M5.4. Evidence representation is constrained by revision 0003.

## Scheduling and operations

| Table | Main fields and relationships |
| --- | --- |
| reminders | id, user_id, obligation_id, scheduled_at, channel, status, dedupe_key, sent_at, timestamps |
| notifications | id, user_id, optional reminder_id, notification_type, title, body, payload, read_at, created_at |
| notification_attempts | id, user_id, reminder_id, channel, attempted_at, result, provider_message_id, error_code |
| background_jobs | id, optional user_id, job_type, payload, status, priority, available_at, attempts, max_attempts, lease_expires_at, locked_by, dedupe_key, started_at, finished_at, last_error, timestamps |
| audit_logs | id, optional user_id, entity_type, entity_id, action, metadata, occurred_at |

The baseline defines indexes for common user, status, date, and queue lookups. Reminder and job deduplication rules need to be made concrete with the relevant milestones.

## Lifecycle and retention

Obligation status is proposed, active, cancelled, or superseded. Progress is open, in_progress, awaiting_verification, or verified. Suggestions are pending, accepted, rejected, or dismissed. Preserve important history when archiving records.

This document summarizes the supplied model. The original specification remains the reference for field lengths, detailed constraints, indexes, and status lists. The current initial migration covers the non-authentication domain mappings. Identity provider and session tables and cross-user integrity enforcement remain outstanding. Internal repository operations are available without public CRUD routes. See backend/README.md for migration and test commands.

## M1 mapping coverage

The baseline maps 21 tables; revision 0002_extraction_provenance adds the optional source-file reference. The offline migration metadata test compares
column types, nullability, primary-key flags, server defaults, foreign keys,
unique and check constraints, and indexes (including PostgreSQL predicates)
with the ORM mappings. It does not replace execution against PostgreSQL.

| Area | Tables | Status |
| --- | --- | --- |
| Identity and settings | users, user_settings | Mapped; oauth_accounts and user_sessions remain blocked pending authorized review. |
| Documents and extraction | documents, document_files, extraction_runs, extracted_fields | Mapped |
| Assets | assets, asset_documents | Mapped |
| Obligations | obligations, obligation_schedules, obligation_documents, obligation_suggestions | Mapped |
| Actions and verification | actions, action_dependencies, evidence, verifications | Mapped |
| Scheduling and operations | reminders, notifications, notification_attempts, background_jobs, audit_logs | Mapped |

Ownership columns alone do not establish cross-user integrity. Cross-user
integrity and identity-specific design remain blocked pending authorized review.
No public CRUD routes are provided. File-version provenance, schedule occurrence
uniqueness and month-end behavior, dependency cycles, and evidence storage
semantics remain open decisions as noted above.

## M1 follow-up status

Revision 0002_extraction_provenance adds a nullable source file reference and
same-document foreign key. Existing rows are preserved with a null reference.
Downgrading to 0001 removes the reference and therefore loses any values recorded
in that column. Preserve those values before any real downgrade.

Identity-provider accounts and sessions remain unimplemented. Cross-user integrity
requires a separate authorized review and implementation. The test fixture refuses
live tests unless the selected database is named lifeos_test.

The current schema retains global uniqueness for reminder dedupe_key and for
non-null job dedupe_key. Recurrence occurrence uniqueness, dependency cycles,
evidence storage rules and remaining status vocabularies still require approved
design decisions. See DECISIONS.md for proposals.

## Revision 0003 domain constraints

An obligation has both schedule_id and occurrence_date, or neither. The partial
unique index permits one non-superseded record per schedule and occurrence date.
Cancelled records still occupy the occurrence. Superseded versions retain the
same occurrence date and remain available as history. The database does not
automatically populate or freeze the date; future writers must preserve it.

Evidence types are document_file, uploaded and text. Document-file evidence
requires a file reference and no storage key. Uploaded evidence requires a
nonblank storage key and no document-file reference. Text evidence requires a
nonblank note and neither file reference. File evidence may also have a note.
Exactly one action or obligation target remains required.

Revision 0003 does not infer dates or rewrite historical records. Existing
scheduled obligations without occurrence dates or incompatible evidence cause
the upgrade to fail. Reconcile these records before applying the revision.

## Revision 0004 auth and sessions

Revision `0004_auth_and_sessions` adds nullable `password_hash` and
`email_verified_at` columns to `users` and introduces:

| Table | Purpose |
| --- | --- |
| `oauth_accounts` | Linked external identities (`provider='google'`, `provider_subject`, `email`); stores no provider access/refresh tokens |
| `user_sessions` | Backend-managed sessions storing only SHA-256 `token_hash`, expiry, and revocation timestamp |
| `oauth_states` | Short-lived server-side OAuth `state_hash`, `nonce`, and `flow` (`login`/`link`) |

Downgrading `0004` drops those three tables and removes the two added `users` columns.

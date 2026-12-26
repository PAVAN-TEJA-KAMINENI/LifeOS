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

File versions have a unique document and version number and at most one current version. A field key and ordinal are unique within a run. The exact file version used by a run needs a decision before M3.

## Assets and obligations

| Table | Main fields and relationships |
| --- | --- |
| assets | id, user_id, name, asset_type, description, attributes, status, timestamps |
| asset_documents | asset_id, document_id, user_id, relationship_type, created_at |
| obligation_suggestions | id, user_id, document_id, optional extraction_run_id, title, obligation_type, candidate_due_date, candidate_amount, currency, confidence, reason, source_reference, status, resolved_obligation_id, reviewed_at, timestamps |
| obligation_schedules | id, user_id, title, frequency, interval_count, anchor_date, next_due_date, end_date, timezone, is_active, timestamps |
| obligations | id, user_id, optional asset_id and schedule_id, title, description, obligation_type, status, progress_status, due_date, amount, currency, source_type, confidence, completed_at, supersedes_obligation_id, timestamps |
| obligation_documents | obligation_id, document_id, user_id, relationship_type, created_at |

The two link tables use composite primary keys. A schedule is a rule and each occurrence is a separate obligation. Administrative status and progress are stored separately. Due-soon and overdue are derived conditions. Occurrence uniqueness and month-end behavior remain open decisions.

## Actions and verification

| Table | Main fields and relationships |
| --- | --- |
| actions | id, user_id, obligation_id, title, description, status, due_date, position, completed_at, timestamps |
| action_dependencies | action_id, depends_on_action_id, created_at |
| evidence | id, user_id, action_id or obligation_id, document_file_id, storage_key, evidence_type, note, created_at |
| verifications | id, user_id, action_id or obligation_id, optional evidence_id, status, note, verified_at, created_at |

Each evidence or verification row targets exactly one action or obligation. Verification decisions are retained as history. Dependency cycles and the distinction between file references and separate evidence storage require implementation decisions.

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

This document summarizes the supplied model. The original specification remains the reference for field lengths, detailed constraints, indexes, and status lists. No migrations or schema have been created in M0.1.

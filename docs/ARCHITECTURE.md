# Architecture

## Adopted design

LifeOS is a modular monolith with one FastAPI backend, a React and TypeScript frontend built with Vite, PostgreSQL, and a separately runnable Python worker. SQLAlchemy 2 uses synchronous sessions and Alembic manages schema changes.

The API handles user-facing requests. The worker handles document processing, recurrence generation, and reminder dispatch. PostgreSQL holds structured records and durable jobs. A storage adapter separates file operations from the local development filesystem and future object storage.

## Module ownership

| Module | Responsibility |
| --- | --- |
| auth and users | Accounts, sessions, profiles, settings, and account lifecycle |
| documents | Document metadata, versions, and file access |
| extraction | Processing runs, text and OCR adapters, classification, and field provenance |
| assets | Asset records and document relationships |
| obligations | Suggestions, approval, obligations, schedules, and source links |
| actions | Checklists, dependencies, and progress |
| evidence | Evidence associations and verification history |
| reminders | Scheduled reminders, notifications, and delivery attempts |
| dashboard | Summary and activity views |
| jobs | Durable queue, claiming, retries, leases, and handlers |
| audit | History of consequential changes |

Modules communicate through service interfaces. The worker and API share compatible code and database versions.

## Processing model

A document upload creates metadata and schedules processing. The worker extracts text, uses OCR when needed, classifies the document, records field candidates and provenance, and produces pending suggestions. User approval creates a confirmed obligation.

Jobs are persisted, claimed in short transactions, and executed outside the claiming transaction. Retries and expired leases require repeatable handlers. Reminders represent scheduled intent, notifications represent visible messages, and attempts record delivery outcomes.

## Frontend

Use React Router for navigation, TanStack Query for remote state, and React Hook Form with Zod for forms. The baseline leaves the styling choice open. CSS Modules with a small shared stylesheet are the M0 proposal recorded in DECISIONS.md.

## Deployment direction

Start with native local processes while Docker Engine is unavailable. The baseline permits Compose when the engine works. Production hosting and object storage remain deferred decisions.

## M0 boundary

M0 establishes tooling, a minimal API health endpoint, a React shell, and automated checks. Database integration begins in M1. No domain modules or worker are implemented during M0.1.

## M1 persistence boundary

Internal repositories accept a SQLAlchemy session. The database_transaction
context manager shares one session and transaction across repositories, committing
on success and rolling back on exceptions. DatabaseService remains a convenience
for single-operation transactions. No public CRUD routes are exposed.

Extraction runs can record their source document file. The database enforces that
the referenced file belongs to the run's document. Identity and cross-user
integrity work remain outstanding.

## Domain persistence constraints

Revision 0003 adds stable occurrence identity and explicit evidence
representations. Future recurrence services must preserve occurrence dates when
editing deadlines or superseding records, using the shared transaction boundary.

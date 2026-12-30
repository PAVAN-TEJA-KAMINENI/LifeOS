"""Durable PostgreSQL-backed background job queue with leases and retries."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.models.operations import BackgroundJob
from app.services.database import database_transaction

JobHandler = Callable[[Session, dict[str, Any], UUID | None], None]


@dataclass(frozen=True)
class ClaimedJob:
    id: UUID
    job_type: str
    payload: dict[str, Any]
    user_id: UUID | None
    attempts: int
    max_attempts: int


def enqueue_job(
    session: Session,
    *,
    job_type: str,
    payload: dict[str, Any],
    user_id: UUID | None = None,
    priority: int = 0,
    max_attempts: int = 3,
    dedupe_key: str | None = None,
    available_at: datetime | None = None,
) -> BackgroundJob:
    """Enqueue a durable job inside the caller's transaction.

    If a job with the same dedupe_key already exists, return it unchanged.
    """
    if dedupe_key is not None:
        existing = session.scalar(
            select(BackgroundJob).where(BackgroundJob.dedupe_key == dedupe_key)
        )
        if existing is not None:
            return existing
    job = BackgroundJob(
        user_id=user_id,
        job_type=job_type,
        payload=payload,
        status="queued",
        priority=priority,
        available_at=available_at or datetime.now(UTC),
        attempts=0,
        max_attempts=max_attempts,
        dedupe_key=dedupe_key,
    )
    session.add(job)
    session.flush()
    return job


def _is_postgresql(session: Session) -> bool:
    bind = session.get_bind()
    return bind.dialect.name == "postgresql"


def claim_next_job(
    sessions: sessionmaker[Session],
    *,
    worker_id: str,
    lease_seconds: int = 120,
    now: datetime | None = None,
) -> ClaimedJob | None:
    """Claim one available job or reclaim one whose lease has expired."""
    current = now or datetime.now(UTC)
    lease_until = current + timedelta(seconds=lease_seconds)
    with database_transaction(sessions) as session:
        stmt = (
            select(BackgroundJob)
            .where(
                BackgroundJob.attempts < BackgroundJob.max_attempts,
                or_(
                    (BackgroundJob.status == "queued") & (BackgroundJob.available_at <= current),
                    (BackgroundJob.status == "running")
                    & (BackgroundJob.lease_expires_at.is_not(None))
                    & (BackgroundJob.lease_expires_at < current),
                ),
            )
            .order_by(BackgroundJob.priority.desc(), BackgroundJob.available_at.asc())
            .limit(1)
        )
        if _is_postgresql(session):
            stmt = stmt.with_for_update(skip_locked=True)
        job = session.scalar(stmt)
        if job is None:
            return None
        job.status = "running"
        job.attempts += 1
        job.locked_by = worker_id[:100]
        job.lease_expires_at = lease_until
        if job.started_at is None:
            job.started_at = current
        session.flush()
        return ClaimedJob(
            id=job.id,
            job_type=job.job_type,
            payload=dict(job.payload or {}),
            user_id=job.user_id,
            attempts=job.attempts,
            max_attempts=job.max_attempts,
        )


def complete_job(
    sessions: sessionmaker[Session],
    job_id: UUID,
    *,
    now: datetime | None = None,
) -> None:
    current = now or datetime.now(UTC)
    with database_transaction(sessions) as session:
        job = session.get(BackgroundJob, job_id)
        if job is None:
            return
        job.status = "succeeded"
        job.finished_at = current
        job.lease_expires_at = None
        job.locked_by = None
        job.last_error = None


def fail_job(
    sessions: sessionmaker[Session],
    job_id: UUID,
    error_message: str,
    *,
    retry_delay_seconds: int | None = None,
    now: datetime | None = None,
) -> str:
    """Record failure and either requeue with backoff or mark permanently failed."""
    current = now or datetime.now(UTC)
    with database_transaction(sessions) as session:
        job = session.get(BackgroundJob, job_id)
        if job is None:
            return "missing"
        job.last_error = error_message[:2000]
        job.lease_expires_at = None
        job.locked_by = None
        if job.attempts >= job.max_attempts:
            job.status = "failed"
            job.finished_at = current
            return "failed"
        delay = (
            retry_delay_seconds
            if retry_delay_seconds is not None
            else min(300, 15 * (2 ** max(0, job.attempts - 1)))
        )
        job.status = "queued"
        job.available_at = current + timedelta(seconds=delay)
        return "queued"


def run_one_job(
    sessions: sessionmaker[Session],
    handlers: dict[str, JobHandler],
    *,
    worker_id: str,
    lease_seconds: int = 120,
    now: datetime | None = None,
) -> str | None:
    """Claim and execute a single job outside the claiming transaction."""
    claimed = claim_next_job(sessions, worker_id=worker_id, lease_seconds=lease_seconds, now=now)
    if claimed is None:
        return None
    handler = handlers.get(claimed.job_type)
    if handler is None:
        return fail_job(
            sessions,
            claimed.id,
            f"No handler registered for job type '{claimed.job_type}'.",
            now=now,
        )
    try:
        with database_transaction(sessions) as session:
            handler(session, claimed.payload, claimed.user_id)
    except Exception as exc:  # noqa: BLE001 — worker must record and retry/fail durably
        return fail_job(sessions, claimed.id, str(exc), now=now)
    complete_job(sessions, claimed.id, now=now)
    return "succeeded"

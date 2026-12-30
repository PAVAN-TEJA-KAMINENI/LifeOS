"""Separately runnable background worker for durable PostgreSQL jobs.

Run with: uv run --locked python -m app.worker
"""

from __future__ import annotations

import logging
import socket
import time
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import create_database_engine, create_session_factory
from app.services.extraction import run_extraction_for_document
from app.services.jobs import JobHandler, run_one_job
from app.services.obligations import generate_schedule_occurrences
from app.services.reminders import dispatch_reminder_job
from app.services.storage import LocalStorageAdapter, StorageAdapter

logger = logging.getLogger(__name__)


def build_default_handlers(storage: StorageAdapter) -> dict[str, JobHandler]:
    """Create the registered idempotent job handlers."""

    def handle_extract(session: Session, payload: dict[str, Any], _user_id: UUID | None) -> None:
        document_id = UUID(str(payload["document_id"]))
        source_file_raw = payload.get("source_document_file_id")
        source_file_id = UUID(str(source_file_raw)) if source_file_raw else None
        run_extraction_for_document(
            session,
            storage,
            document_id=document_id,
            source_document_file_id=source_file_id,
        )

    def handle_schedule(session: Session, payload: dict[str, Any], user_id: UUID | None) -> None:
        if user_id is None:
            raise ValueError("generate_schedule job requires user_id.")
        schedule_id = UUID(str(payload["schedule_id"]))
        until_date = date.fromisoformat(str(payload["until_date"]))
        generate_schedule_occurrences(
            session,
            user_id=user_id,
            schedule_id=schedule_id,
            until_date=until_date,
            obligation_type=str(payload.get("obligation_type", "recurring")),
        )

    def handle_reminder(session: Session, payload: dict[str, Any], _user_id: UUID | None) -> None:
        reminder_id = UUID(str(payload["reminder_id"]))
        dispatch_reminder_job(session, reminder_id=reminder_id)

    return {
        "extract_document": handle_extract,
        "generate_schedule": handle_schedule,
        "dispatch_reminder": handle_reminder,
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = get_settings()
    engine = create_database_engine(settings)
    sessions = create_session_factory(engine)
    storage = LocalStorageAdapter(settings.storage_root)
    handlers = build_default_handlers(storage)
    worker_id = f"{socket.gethostname()}-lifeos-worker"
    logger.info("LifeOS worker %s started (poll=%ss)", worker_id, settings.worker_poll_seconds)
    try:
        while True:
            result = run_one_job(
                sessions,
                handlers,
                worker_id=worker_id,
                lease_seconds=settings.worker_lease_seconds,
            )
            if result is None:
                time.sleep(settings.worker_poll_seconds)
            else:
                logger.info("Processed job with result=%s", result)
    except KeyboardInterrupt:
        logger.info("Worker stopped.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

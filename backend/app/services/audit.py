"""Append-only application audit log helper."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.operations import AuditLog


def record_audit(
    session: Session,
    *,
    user_id: UUID | None,
    entity_type: str,
    entity_id: UUID | None,
    action: str,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an audit event inside the caller's active transaction.

    Callers must never pass passwords, session tokens, or raw document bytes.
    """
    entry = AuditLog(
        user_id=user_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        event_metadata=metadata or {},
    )
    session.add(entry)
    return entry

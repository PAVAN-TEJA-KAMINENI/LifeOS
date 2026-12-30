"""Evidence association and immutable verification decision history service."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.models.documents import DocumentFile
from app.models.obligations import Action, Obligation
from app.models.operations import Evidence, Verification
from app.schemas.evidence import (
    EvidenceCreate,
    EvidenceRead,
    VerificationCreate,
    VerificationRead,
)
from app.services.audit import record_audit
from app.services.database import database_transaction


def _require_target(
    session: Session,
    user_id: UUID,
    *,
    action_id: UUID | None = None,
    obligation_id: UUID | None = None,
) -> tuple[Action | None, Obligation | None]:
    if (action_id is None) == (obligation_id is None):
        raise AppError(
            "invalid_target", "Specify exactly one action or obligation target.", status_code=422
        )
    if action_id is not None:
        action = session.scalar(
            select(Action).where(Action.id == action_id, Action.user_id == user_id)
        )
        if action is None:
            raise AppError("not_found", "Action not found.", status_code=404)
        return action, None
    obligation = session.scalar(
        select(Obligation).where(Obligation.id == obligation_id, Obligation.user_id == user_id)
    )
    if obligation is None:
        raise AppError("not_found", "Obligation not found.", status_code=404)
    return None, obligation


def add_evidence(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    payload: EvidenceCreate,
    action_id: UUID | None = None,
    obligation_id: UUID | None = None,
) -> EvidenceRead:
    with database_transaction(sessions) as session:
        _require_target(session, user_id, action_id=action_id, obligation_id=obligation_id)
        if payload.document_file_id is not None:
            file_row = session.scalar(
                select(DocumentFile).where(
                    DocumentFile.id == payload.document_file_id,
                    DocumentFile.user_id == user_id,
                )
            )
            if file_row is None:
                raise AppError("not_found", "Document file not found.", status_code=404)
        evidence = Evidence(
            user_id=user_id,
            action_id=action_id,
            obligation_id=obligation_id,
            document_file_id=payload.document_file_id,
            storage_key=payload.storage_key.strip() if payload.storage_key else None,
            evidence_type=payload.evidence_type,
            note=payload.note,
        )
        session.add(evidence)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="evidence",
            entity_id=evidence.id,
            action="evidence.added",
            metadata={
                "evidence_type": evidence.evidence_type,
                "action_id": str(action_id) if action_id else None,
                "obligation_id": str(obligation_id) if obligation_id else None,
            },
        )
        return EvidenceRead.model_validate(evidence)


def list_evidence(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    action_id: UUID | None = None,
    obligation_id: UUID | None = None,
) -> list[EvidenceRead]:
    with database_transaction(sessions) as session:
        _require_target(session, user_id, action_id=action_id, obligation_id=obligation_id)
        stmt = select(Evidence).where(Evidence.user_id == user_id)
        if action_id is not None:
            stmt = stmt.where(Evidence.action_id == action_id)
        else:
            stmt = stmt.where(Evidence.obligation_id == obligation_id)
        rows = list(session.scalars(stmt.order_by(Evidence.created_at.desc())))
        return [EvidenceRead.model_validate(r) for r in rows]


def record_verification(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    payload: VerificationCreate,
    action_id: UUID | None = None,
    obligation_id: UUID | None = None,
) -> VerificationRead:
    with database_transaction(sessions) as session:
        action, obligation = _require_target(
            session, user_id, action_id=action_id, obligation_id=obligation_id
        )
        if payload.evidence_id is not None:
            ev = session.scalar(
                select(Evidence).where(
                    Evidence.id == payload.evidence_id, Evidence.user_id == user_id
                )
            )
            if ev is None:
                raise AppError("not_found", "Evidence record not found.", status_code=404)
            if action_id is not None and ev.action_id != action_id:
                raise AppError(
                    "evidence_target_mismatch",
                    "Evidence does not belong to this action.",
                    status_code=422,
                )
            if obligation_id is not None and ev.obligation_id != obligation_id:
                raise AppError(
                    "evidence_target_mismatch",
                    "Evidence does not belong to this obligation.",
                    status_code=422,
                )
        now = datetime.now(UTC)
        verification = Verification(
            user_id=user_id,
            action_id=action_id,
            obligation_id=obligation_id,
            evidence_id=payload.evidence_id,
            status=payload.status,
            note=payload.note,
            verified_at=now,
        )
        session.add(verification)
        session.flush()
        if obligation is not None:
            if payload.status == "approved":
                obligation.progress_status = "verified"
                obligation.completed_at = now
            elif payload.status in {"rejected", "needs_more_info"}:
                obligation.progress_status = "awaiting_verification"
        if action is not None and payload.status == "approved" and action.status != "completed":
            action.status = "completed"
            action.completed_at = now
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="verification",
            entity_id=verification.id,
            action=f"verification.{payload.status}",
            metadata={
                "action_id": str(action_id) if action_id else None,
                "obligation_id": str(obligation_id) if obligation_id else None,
            },
        )
        return VerificationRead.model_validate(verification)


def list_verifications(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    action_id: UUID | None = None,
    obligation_id: UUID | None = None,
) -> list[VerificationRead]:
    with database_transaction(sessions) as session:
        _require_target(session, user_id, action_id=action_id, obligation_id=obligation_id)
        stmt = select(Verification).where(Verification.user_id == user_id)
        if action_id is not None:
            stmt = stmt.where(Verification.action_id == action_id)
        else:
            stmt = stmt.where(Verification.obligation_id == obligation_id)
        rows = list(session.scalars(stmt.order_by(Verification.verified_at.desc())))
        return [VerificationRead.model_validate(r) for r in rows]

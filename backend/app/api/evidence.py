"""Evidence and verification endpoints under /api/v1."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter

from app.core.dependencies import CurrentUser, SessionFactory
from app.schemas.evidence import (
    EvidenceCreate,
    EvidenceRead,
    VerificationCreate,
    VerificationRead,
)
from app.services.evidence import (
    add_evidence,
    list_evidence,
    list_verifications,
    record_verification,
)

router = APIRouter(prefix="/api/v1", tags=["evidence"])


@router.get("/actions/{action_id}/evidence", response_model=list[EvidenceRead])
def get_action_evidence(
    action_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> list[EvidenceRead]:
    return list_evidence(sessions, user_id=current_user.id, action_id=action_id)


@router.post("/actions/{action_id}/evidence", response_model=EvidenceRead, status_code=201)
def post_action_evidence(
    action_id: UUID,
    payload: EvidenceCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> EvidenceRead:
    return add_evidence(sessions, user_id=current_user.id, action_id=action_id, payload=payload)


@router.get("/obligations/{obligation_id}/evidence", response_model=list[EvidenceRead])
def get_obligation_evidence(
    obligation_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> list[EvidenceRead]:
    return list_evidence(sessions, user_id=current_user.id, obligation_id=obligation_id)


@router.post("/obligations/{obligation_id}/evidence", response_model=EvidenceRead, status_code=201)
def post_obligation_evidence(
    obligation_id: UUID,
    payload: EvidenceCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> EvidenceRead:
    return add_evidence(
        sessions, user_id=current_user.id, obligation_id=obligation_id, payload=payload
    )


@router.post("/actions/{action_id}/verify", response_model=VerificationRead, status_code=201)
def post_verify_action(
    action_id: UUID,
    payload: VerificationCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> VerificationRead:
    return record_verification(
        sessions, user_id=current_user.id, action_id=action_id, payload=payload
    )


@router.get("/actions/{action_id}/verifications", response_model=list[VerificationRead])
def get_action_verifications(
    action_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> list[VerificationRead]:
    return list_verifications(sessions, user_id=current_user.id, action_id=action_id)


@router.post(
    "/obligations/{obligation_id}/verify", response_model=VerificationRead, status_code=201
)
def post_verify_obligation(
    obligation_id: UUID,
    payload: VerificationCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> VerificationRead:
    return record_verification(
        sessions, user_id=current_user.id, obligation_id=obligation_id, payload=payload
    )


@router.get("/obligations/{obligation_id}/verifications", response_model=list[VerificationRead])
def get_obligation_verifications(
    obligation_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> list[VerificationRead]:
    return list_verifications(sessions, user_id=current_user.id, obligation_id=obligation_id)

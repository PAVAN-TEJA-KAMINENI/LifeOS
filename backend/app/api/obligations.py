"""Obligation, suggestion, and schedule endpoints under /api/v1."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query

from app.core.dependencies import AppSettings, CurrentUser, SessionFactory
from app.schemas.common import PageResponse
from app.schemas.obligations import (
    ObligationCreate,
    ObligationRead,
    ObligationScheduleCreate,
    ObligationScheduleRead,
    ObligationScheduleUpdate,
    ObligationSuggestionRead,
    ObligationSupersedeRequest,
    ObligationUpdate,
    ScheduleGenerateRequest,
    ScheduleGenerateResponse,
    SuggestionAcceptRequest,
)
from app.services.database import database_transaction
from app.services.obligations import (
    accept_suggestion,
    cancel_obligation,
    create_obligation,
    create_schedule,
    generate_schedule_occurrences,
    get_obligation,
    list_obligations,
    list_schedules,
    list_suggestions,
    reject_suggestion,
    supersede_obligation,
    update_obligation,
    update_schedule,
)

router = APIRouter(prefix="/api/v1", tags=["obligations"])


@router.get("/obligation-suggestions", response_model=PageResponse[ObligationSuggestionRead])
def get_suggestions(
    current_user: CurrentUser,
    sessions: SessionFactory,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    status: str | None = None,
    document_id: UUID | None = None,
) -> PageResponse[ObligationSuggestionRead]:
    items, total = list_suggestions(
        sessions,
        user_id=current_user.id,
        offset=offset,
        limit=limit,
        status=status,
        document_id=document_id,
    )
    return PageResponse(items=items, total=total, offset=offset, limit=limit)


@router.post("/obligation-suggestions/{suggestion_id}/accept", response_model=ObligationRead)
def post_accept_suggestion(
    suggestion_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
    payload: SuggestionAcceptRequest | None = None,
) -> ObligationRead:
    return accept_suggestion(
        sessions,
        user_id=current_user.id,
        suggestion_id=suggestion_id,
        payload=payload,
        due_soon_days=settings.due_soon_days,
    )


@router.post(
    "/obligation-suggestions/{suggestion_id}/reject", response_model=ObligationSuggestionRead
)
def post_reject_suggestion(
    suggestion_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ObligationSuggestionRead:
    return reject_suggestion(sessions, user_id=current_user.id, suggestion_id=suggestion_id)


@router.get("/obligations", response_model=PageResponse[ObligationRead])
def get_obligations(
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    status: str | None = None,
    progress_status: str | None = None,
    obligation_type: str | None = None,
    q: str | None = None,
) -> PageResponse[ObligationRead]:
    items, total = list_obligations(
        sessions,
        user_id=current_user.id,
        offset=offset,
        limit=limit,
        status=status,
        progress_status=progress_status,
        obligation_type=obligation_type,
        query=q,
        due_soon_days=settings.due_soon_days,
    )
    return PageResponse(items=items, total=total, offset=offset, limit=limit)


@router.post("/obligations", response_model=ObligationRead, status_code=201)
def post_obligation(
    payload: ObligationCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> ObligationRead:
    return create_obligation(
        sessions,
        user_id=current_user.id,
        payload=payload,
        due_soon_days=settings.due_soon_days,
    )


@router.get("/obligations/{obligation_id}", response_model=ObligationRead)
def get_obligation_by_id(
    obligation_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> ObligationRead:
    return get_obligation(
        sessions,
        user_id=current_user.id,
        obligation_id=obligation_id,
        due_soon_days=settings.due_soon_days,
    )


@router.patch("/obligations/{obligation_id}", response_model=ObligationRead)
def patch_obligation(
    obligation_id: UUID,
    payload: ObligationUpdate,
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> ObligationRead:
    return update_obligation(
        sessions,
        user_id=current_user.id,
        obligation_id=obligation_id,
        payload=payload,
        due_soon_days=settings.due_soon_days,
    )


@router.post("/obligations/{obligation_id}/cancel", response_model=ObligationRead)
def post_cancel_obligation(
    obligation_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> ObligationRead:
    return cancel_obligation(
        sessions,
        user_id=current_user.id,
        obligation_id=obligation_id,
        due_soon_days=settings.due_soon_days,
    )


@router.post(
    "/obligations/{obligation_id}/supersede", response_model=ObligationRead, status_code=201
)
def post_supersede_obligation(
    obligation_id: UUID,
    payload: ObligationSupersedeRequest,
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> ObligationRead:
    return supersede_obligation(
        sessions,
        user_id=current_user.id,
        obligation_id=obligation_id,
        payload=payload,
        due_soon_days=settings.due_soon_days,
    )


@router.get("/obligation-schedules", response_model=list[ObligationScheduleRead])
def get_schedules(
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> list[ObligationScheduleRead]:
    return list_schedules(sessions, user_id=current_user.id)


@router.post("/obligation-schedules", response_model=ObligationScheduleRead, status_code=201)
def post_schedule(
    payload: ObligationScheduleCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ObligationScheduleRead:
    return create_schedule(sessions, user_id=current_user.id, payload=payload)


@router.patch("/obligation-schedules/{schedule_id}", response_model=ObligationScheduleRead)
def patch_schedule(
    schedule_id: UUID,
    payload: ObligationScheduleUpdate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ObligationScheduleRead:
    return update_schedule(
        sessions, user_id=current_user.id, schedule_id=schedule_id, payload=payload
    )


@router.post(
    "/obligation-schedules/{schedule_id}/generate",
    response_model=ScheduleGenerateResponse,
)
def post_generate_schedule(
    schedule_id: UUID,
    payload: ScheduleGenerateRequest,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ScheduleGenerateResponse:
    with database_transaction(sessions) as session:
        return generate_schedule_occurrences(
            session,
            user_id=current_user.id,
            schedule_id=schedule_id,
            until_date=payload.until_date,
            obligation_type=payload.obligation_type,
        )

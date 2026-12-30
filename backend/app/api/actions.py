"""Action and dependency endpoints under /api/v1."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUser, SessionFactory
from app.schemas.actions import (
    ActionCreate,
    ActionDependencyCreate,
    ActionRead,
    ActionUpdate,
)
from app.services.actions import (
    add_action_dependency,
    complete_action,
    create_action,
    list_all_actions,
    list_obligation_actions,
    remove_action_dependency,
    skip_action,
    update_action,
)

router = APIRouter(prefix="/api/v1", tags=["actions"])


@router.get("/actions", response_model=list[ActionRead])
def get_all_actions(
    current_user: CurrentUser,
    sessions: SessionFactory,
    status: str | None = None,
    limit: int = Query(default=100, ge=1, le=200),
) -> list[ActionRead]:
    return list_all_actions(sessions, user_id=current_user.id, status=status, limit=limit)


@router.get("/obligations/{obligation_id}/actions", response_model=list[ActionRead])
def get_obligation_actions(
    obligation_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> list[ActionRead]:
    return list_obligation_actions(sessions, user_id=current_user.id, obligation_id=obligation_id)


@router.post("/obligations/{obligation_id}/actions", response_model=ActionRead, status_code=201)
def post_obligation_action(
    obligation_id: UUID,
    payload: ActionCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ActionRead:
    return create_action(
        sessions,
        user_id=current_user.id,
        obligation_id=obligation_id,
        payload=payload,
    )


@router.patch("/actions/{action_id}", response_model=ActionRead)
def patch_action(
    action_id: UUID,
    payload: ActionUpdate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ActionRead:
    return update_action(sessions, user_id=current_user.id, action_id=action_id, payload=payload)


@router.post("/actions/{action_id}/complete", response_model=ActionRead)
def post_complete_action(
    action_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ActionRead:
    return complete_action(sessions, user_id=current_user.id, action_id=action_id)


@router.post("/actions/{action_id}/skip", response_model=ActionRead)
def post_skip_action(
    action_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ActionRead:
    return skip_action(sessions, user_id=current_user.id, action_id=action_id)


@router.post("/actions/{action_id}/dependencies", response_model=ActionRead, status_code=201)
def post_action_dependency(
    action_id: UUID,
    payload: ActionDependencyCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ActionRead:
    return add_action_dependency(
        sessions,
        user_id=current_user.id,
        action_id=action_id,
        depends_on_action_id=payload.depends_on_action_id,
    )


@router.delete("/actions/{action_id}/dependencies/{depends_on_id}", response_model=ActionRead)
def delete_action_dependency(
    action_id: UUID,
    depends_on_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> ActionRead:
    return remove_action_dependency(
        sessions,
        user_id=current_user.id,
        action_id=action_id,
        depends_on_action_id=depends_on_id,
    )

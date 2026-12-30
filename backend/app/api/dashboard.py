"""Dashboard summary, activity, and baseline search endpoints under /api/v1."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.core.dependencies import AppSettings, CurrentUser, SessionFactory
from app.schemas.common import PageResponse
from app.schemas.dashboard import ActivityItemRead, DashboardSummaryRead, SearchResponse
from app.services.dashboard import (
    get_dashboard_activity,
    get_dashboard_summary,
    search_workspace,
)

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/dashboard/summary", response_model=DashboardSummaryRead)
def read_summary(
    current_user: CurrentUser,
    sessions: SessionFactory,
    settings: AppSettings,
) -> DashboardSummaryRead:
    return get_dashboard_summary(
        sessions,
        user_id=current_user.id,
        due_soon_days=settings.due_soon_days,
    )


@router.get("/dashboard/activity", response_model=PageResponse[ActivityItemRead])
def read_activity(
    current_user: CurrentUser,
    sessions: SessionFactory,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
) -> PageResponse[ActivityItemRead]:
    items, total = get_dashboard_activity(
        sessions, user_id=current_user.id, offset=offset, limit=limit
    )
    return PageResponse(items=items, total=total, offset=offset, limit=limit)


@router.get("/search", response_model=SearchResponse)
def read_search(
    current_user: CurrentUser,
    sessions: SessionFactory,
    q: str = Query(default="", max_length=200),
) -> SearchResponse:
    return search_workspace(sessions, user_id=current_user.id, query=q)

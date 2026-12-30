"""Dashboard summary, audit activity, and baseline search service."""

from __future__ import annotations

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.models.documents import Document
from app.models.obligations import Action, Asset, Obligation, ObligationSuggestion
from app.models.operations import AuditLog, Notification
from app.schemas.dashboard import (
    ActivityItemRead,
    DashboardSummaryRead,
    SearchResponse,
    SearchResultItem,
    UpcomingResponsibility,
)
from app.services.database import database_transaction


def get_dashboard_summary(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    today: date | None = None,
    due_soon_days: int = 7,
) -> DashboardSummaryRead:
    ref = today or date.today()
    soon_end = ref + timedelta(days=due_soon_days)
    with database_transaction(sessions) as session:
        docs_total = int(
            session.scalar(
                select(func.count()).select_from(Document).where(Document.user_id == user_id)
            )
            or 0
        )
        docs_review = int(
            session.scalar(
                select(func.count())
                .select_from(Document)
                .where(Document.user_id == user_id, Document.status == "needs_review")
            )
            or 0
        )
        pending_suggestions = int(
            session.scalar(
                select(func.count())
                .select_from(ObligationSuggestion)
                .where(
                    ObligationSuggestion.user_id == user_id,
                    ObligationSuggestion.status == "pending",
                )
            )
            or 0
        )
        obligations_active = int(
            session.scalar(
                select(func.count())
                .select_from(Obligation)
                .where(Obligation.user_id == user_id, Obligation.status == "active")
            )
            or 0
        )
        obligations_overdue = int(
            session.scalar(
                select(func.count())
                .select_from(Obligation)
                .where(
                    Obligation.user_id == user_id,
                    Obligation.status == "active",
                    Obligation.progress_status != "verified",
                    Obligation.due_date.is_not(None),
                    Obligation.due_date < ref,
                )
            )
            or 0
        )
        obligations_due_soon = int(
            session.scalar(
                select(func.count())
                .select_from(Obligation)
                .where(
                    Obligation.user_id == user_id,
                    Obligation.status == "active",
                    Obligation.progress_status != "verified",
                    Obligation.due_date.is_not(None),
                    Obligation.due_date >= ref,
                    Obligation.due_date <= soon_end,
                )
            )
            or 0
        )
        obligations_verified = int(
            session.scalar(
                select(func.count())
                .select_from(Obligation)
                .where(
                    Obligation.user_id == user_id,
                    Obligation.progress_status == "verified",
                )
            )
            or 0
        )
        assets_total = int(
            session.scalar(select(func.count()).select_from(Asset).where(Asset.user_id == user_id))
            or 0
        )
        actions_open = int(
            session.scalar(
                select(func.count())
                .select_from(Action)
                .where(Action.user_id == user_id, Action.status.in_(("todo", "in_progress")))
            )
            or 0
        )
        notifications_unread = int(
            session.scalar(
                select(func.count())
                .select_from(Notification)
                .where(Notification.user_id == user_id, Notification.read_at.is_(None))
            )
            or 0
        )
        upcoming = [
            UpcomingResponsibility(
                id=row.id,
                title=row.title,
                due_date=row.due_date,
                amount=row.amount,
                currency=row.currency,
            )
            for row in session.scalars(
                select(Obligation)
                .where(
                    Obligation.user_id == user_id,
                    Obligation.status == "active",
                    Obligation.progress_status != "verified",
                    Obligation.due_date >= ref,
                )
                .order_by(Obligation.due_date.asc(), Obligation.id.asc())
                .limit(5)
            )
            if row.due_date is not None
        ]
        return DashboardSummaryRead(
            documents_total=docs_total,
            documents_needs_review=docs_review,
            pending_suggestions=pending_suggestions,
            obligations_active=obligations_active,
            obligations_due_soon=obligations_due_soon,
            obligations_overdue=obligations_overdue,
            obligations_verified=obligations_verified,
            assets_total=assets_total,
            actions_open=actions_open,
            notifications_unread=notifications_unread,
            upcoming=upcoming,
        )


def get_dashboard_activity(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    offset: int = 0,
    limit: int = 25,
) -> tuple[list[ActivityItemRead], int]:
    filters = [AuditLog.user_id == user_id]
    with database_transaction(sessions) as session:
        total = int(session.scalar(select(func.count()).select_from(AuditLog).where(*filters)) or 0)
        rows = list(
            session.scalars(
                select(AuditLog)
                .where(*filters)
                .order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        items = [
            ActivityItemRead(
                id=row.id,
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                action=row.action,
                metadata=dict(row.event_metadata or {}),
                occurred_at=row.occurred_at,
            )
            for row in rows
        ]
        return items, total


def search_workspace(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    query: str,
    limit_per_kind: int = 10,
) -> SearchResponse:
    cleaned = query.strip()
    if not cleaned:
        return SearchResponse(query="", results=[])
    pattern = f"%{cleaned}%"
    results: list[SearchResultItem] = []
    with database_transaction(sessions) as session:
        for doc in session.scalars(
            select(Document)
            .where(
                Document.user_id == user_id,
                or_(Document.title.ilike(pattern), Document.notes.ilike(pattern)),
            )
            .order_by(Document.updated_at.desc())
            .limit(limit_per_kind)
        ):
            results.append(
                SearchResultItem(
                    kind="document",
                    id=doc.id,
                    title=doc.title,
                    subtitle=doc.document_type,
                    status=doc.status,
                    path=f"/documents/{doc.id}",
                )
            )
        for asset in session.scalars(
            select(Asset)
            .where(
                Asset.user_id == user_id,
                or_(Asset.name.ilike(pattern), Asset.description.ilike(pattern)),
            )
            .order_by(Asset.updated_at.desc())
            .limit(limit_per_kind)
        ):
            results.append(
                SearchResultItem(
                    kind="asset",
                    id=asset.id,
                    title=asset.name,
                    subtitle=asset.asset_type,
                    status=asset.status,
                    path=f"/assets/{asset.id}",
                )
            )
        for obligation in session.scalars(
            select(Obligation)
            .where(
                Obligation.user_id == user_id,
                or_(Obligation.title.ilike(pattern), Obligation.description.ilike(pattern)),
            )
            .order_by(Obligation.updated_at.desc())
            .limit(limit_per_kind)
        ):
            results.append(
                SearchResultItem(
                    kind="obligation",
                    id=obligation.id,
                    title=obligation.title,
                    subtitle=obligation.due_date.isoformat() if obligation.due_date else None,
                    status=obligation.status,
                    path=f"/obligations/{obligation.id}",
                )
            )
        for action in session.scalars(
            select(Action)
            .where(
                Action.user_id == user_id,
                or_(Action.title.ilike(pattern), Action.description.ilike(pattern)),
            )
            .order_by(Action.updated_at.desc())
            .limit(limit_per_kind)
        ):
            results.append(
                SearchResultItem(
                    kind="action",
                    id=action.id,
                    title=action.title,
                    subtitle=action.due_date.isoformat() if action.due_date else None,
                    status=action.status,
                    path=f"/obligations/{action.obligation_id}",
                )
            )
    return SearchResponse(query=cleaned, results=results)

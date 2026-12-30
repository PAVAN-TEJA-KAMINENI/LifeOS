"""Action checklist ordering, completion, skipping, and dependency-cycle validation."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.models.obligations import Action, ActionDependency, Obligation
from app.schemas.actions import ActionCreate, ActionRead, ActionUpdate
from app.services.action_dependencies import DependencyCycleError, validate_dependency
from app.services.audit import record_audit
from app.services.database import database_transaction


def _get_owned_obligation(
    session: Session, user_id: UUID, obligation_id: UUID, *, for_update: bool = False
) -> Obligation:
    stmt = select(Obligation).where(Obligation.id == obligation_id, Obligation.user_id == user_id)
    if for_update and session.get_bind().dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    obligation = session.scalar(stmt)
    if obligation is None:
        raise AppError("not_found", "Obligation not found.", status_code=404)
    return obligation


def _get_owned_action(session: Session, user_id: UUID, action_id: UUID) -> Action:
    action = session.scalar(select(Action).where(Action.id == action_id, Action.user_id == user_id))
    if action is None:
        raise AppError("not_found", "Action not found.", status_code=404)
    return action


def _to_action_reads(session: Session, actions: list[Action]) -> list[ActionRead]:
    if not actions:
        return []
    action_ids = [a.id for a in actions]
    deps_by_action: dict[UUID, list[UUID]] = {}
    for dep in session.scalars(
        select(ActionDependency).where(ActionDependency.action_id.in_(action_ids))
    ):
        deps_by_action.setdefault(dep.action_id, []).append(dep.depends_on_action_id)
    return [
        ActionRead(
            id=a.id,
            obligation_id=a.obligation_id,
            title=a.title,
            description=a.description,
            status=a.status,  # type: ignore[arg-type]
            due_date=a.due_date,
            position=a.position,
            completed_at=a.completed_at,
            depends_on_ids=sorted(deps_by_action.get(a.id, [])),
            created_at=a.created_at,
            updated_at=a.updated_at,
        )
        for a in actions
    ]


def list_all_actions(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    status: str | None = None,
    limit: int = 100,
) -> list[ActionRead]:
    filters = [Action.user_id == user_id]
    if status:
        filters.append(Action.status == status)
    with database_transaction(sessions) as session:
        rows = list(
            session.scalars(
                select(Action)
                .where(*filters)
                .order_by(Action.due_date.asc().nulls_last(), Action.position.asc())
                .limit(limit)
            )
        )
        return _to_action_reads(session, rows)


def list_obligation_actions(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    obligation_id: UUID,
) -> list[ActionRead]:
    with database_transaction(sessions) as session:
        _get_owned_obligation(session, user_id, obligation_id)
        rows = list(
            session.scalars(
                select(Action)
                .where(Action.obligation_id == obligation_id, Action.user_id == user_id)
                .order_by(Action.position.asc(), Action.created_at.asc())
            )
        )
        return _to_action_reads(session, rows)


def create_action(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    obligation_id: UUID,
    payload: ActionCreate,
) -> ActionRead:
    with database_transaction(sessions) as session:
        _get_owned_obligation(session, user_id, obligation_id)
        if payload.position is not None:
            position = payload.position
        else:
            max_pos = session.scalar(
                select(func.max(Action.position)).where(Action.obligation_id == obligation_id)
            )
            position = (max_pos + 1) if max_pos is not None else 0
        action = Action(
            user_id=user_id,
            obligation_id=obligation_id,
            title=payload.title,
            description=payload.description,
            status="todo",
            due_date=payload.due_date,
            position=position,
        )
        session.add(action)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="action",
            entity_id=action.id,
            action="action.created",
            metadata={"obligation_id": str(obligation_id)},
        )
        return _to_action_reads(session, [action])[0]


def update_action(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    action_id: UUID,
    payload: ActionUpdate,
) -> ActionRead:
    with database_transaction(sessions) as session:
        action = _get_owned_action(session, user_id, action_id)
        if "title" in payload.model_fields_set and payload.title is not None:
            action.title = payload.title
        if "description" in payload.model_fields_set:
            action.description = payload.description
        if "due_date" in payload.model_fields_set:
            action.due_date = payload.due_date
        if "position" in payload.model_fields_set and payload.position is not None:
            action.position = payload.position
        if "status" in payload.model_fields_set and payload.status is not None:
            action.status = payload.status
            if payload.status == "completed":
                action.completed_at = datetime.now(UTC)
            elif payload.status in {"todo", "in_progress"}:
                action.completed_at = None
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="action",
            entity_id=action.id,
            action="action.updated",
            metadata={"fields": sorted(payload.model_fields_set)},
        )
        return _to_action_reads(session, [action])[0]


def _sync_obligation_progress(session: Session, obligation_id: UUID) -> None:
    obligation = session.get(Obligation, obligation_id)
    if obligation is None or obligation.progress_status == "verified":
        return
    statuses = list(
        session.scalars(select(Action.status).where(Action.obligation_id == obligation_id))
    )
    if not statuses:
        return
    active = [s for s in statuses if s != "cancelled"]
    if not active:
        return
    if all(s in {"completed", "skipped"} for s in active):
        obligation.progress_status = "awaiting_verification"
    elif any(s in {"in_progress", "completed", "skipped"} for s in active):
        obligation.progress_status = "in_progress"


def complete_action(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    action_id: UUID,
) -> ActionRead:
    with database_transaction(sessions) as session:
        action = _get_owned_action(session, user_id, action_id)
        # Check prerequisites are completed or skipped before completing.
        prereq_ids = list(
            session.scalars(
                select(ActionDependency.depends_on_action_id).where(
                    ActionDependency.action_id == action.id
                )
            )
        )
        if prereq_ids:
            incomplete = session.scalar(
                select(Action.id)
                .where(
                    Action.id.in_(prereq_ids),
                    Action.status.notin_(("completed", "skipped")),
                )
                .limit(1)
            )
            if incomplete is not None:
                raise AppError(
                    "prerequisite_incomplete",
                    "Complete or skip prerequisite actions first.",
                    status_code=409,
                )
        action.status = "completed"
        action.completed_at = datetime.now(UTC)
        session.flush()
        _sync_obligation_progress(session, action.obligation_id)
        record_audit(
            session,
            user_id=user_id,
            entity_type="action",
            entity_id=action.id,
            action="action.completed",
        )
        return _to_action_reads(session, [action])[0]


def skip_action(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    action_id: UUID,
) -> ActionRead:
    with database_transaction(sessions) as session:
        action = _get_owned_action(session, user_id, action_id)
        action.status = "skipped"
        action.completed_at = None
        session.flush()
        _sync_obligation_progress(session, action.obligation_id)
        record_audit(
            session,
            user_id=user_id,
            entity_type="action",
            entity_id=action.id,
            action="action.skipped",
        )
        return _to_action_reads(session, [action])[0]


def add_action_dependency(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    action_id: UUID,
    depends_on_action_id: UUID,
) -> ActionRead:
    if action_id == depends_on_action_id:
        raise AppError("dependency_cycle", "An action cannot depend on itself.", status_code=409)
    with database_transaction(sessions) as session:
        action = _get_owned_action(session, user_id, action_id)
        prereq = _get_owned_action(session, user_id, depends_on_action_id)
        if action.obligation_id != prereq.obligation_id:
            raise AppError(
                "cross_obligation_dependency",
                "Action dependencies must belong to the same obligation.",
                status_code=422,
            )
        # Lock the parent obligation to serialize concurrent dependency graph updates on PostgreSQL.
        _get_owned_obligation(session, user_id, action.obligation_id, for_update=True)
        existing_edges = [
            (row.action_id, row.depends_on_action_id)
            for row in session.scalars(
                select(ActionDependency)
                .join(Action, Action.id == ActionDependency.action_id)
                .where(Action.obligation_id == action.obligation_id)
            )
        ]
        try:
            validate_dependency(action_id, depends_on_action_id, existing_edges)
        except DependencyCycleError as exc:
            raise AppError("dependency_cycle", str(exc), status_code=409) from exc

        existing = session.get(ActionDependency, (action_id, depends_on_action_id))
        if existing is None:
            session.add(
                ActionDependency(action_id=action_id, depends_on_action_id=depends_on_action_id)
            )
            session.flush()
            record_audit(
                session,
                user_id=user_id,
                entity_type="action",
                entity_id=action.id,
                action="action.dependency_added",
                metadata={"depends_on_action_id": str(depends_on_action_id)},
            )
        return _to_action_reads(session, [action])[0]


def remove_action_dependency(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    action_id: UUID,
    depends_on_action_id: UUID,
) -> ActionRead:
    with database_transaction(sessions) as session:
        action = _get_owned_action(session, user_id, action_id)
        existing = session.get(ActionDependency, (action_id, depends_on_action_id))
        if existing is None:
            raise AppError("not_found", "Action dependency not found.", status_code=404)
        session.delete(existing)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="action",
            entity_id=action.id,
            action="action.dependency_removed",
            metadata={"depends_on_action_id": str(depends_on_action_id)},
        )
        return _to_action_reads(session, [action])[0]

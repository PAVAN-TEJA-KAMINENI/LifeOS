"""Obligation lifecycle, suggestion approval, and recurring schedule service."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import cast
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.models.documents import Document, ExtractedField, UserSettings
from app.models.obligations import (
    Action,
    Asset,
    Obligation,
    ObligationDocument,
    ObligationSchedule,
    ObligationSuggestion,
)
from app.models.operations import Reminder
from app.schemas.obligations import (
    DueState,
    ObligationCreate,
    ObligationRead,
    ObligationScheduleCreate,
    ObligationScheduleRead,
    ObligationScheduleUpdate,
    ObligationSuggestionRead,
    ObligationSupersedeRequest,
    ObligationUpdate,
    ScheduleGenerateResponse,
    SuggestionAcceptRequest,
)
from app.services.audit import record_audit
from app.services.database import database_transaction
from app.services.electricity_review import bill_payment_values
from app.services.jobs import enqueue_job
from app.services.recurrence import Frequency, next_occurrence
from app.services.reminders import _reminder_dedupe_key


def derive_due_state(
    obligation: Obligation,
    *,
    today: date | None = None,
    due_soon_days: int = 7,
) -> DueState:
    """Compute due_state from separate administrative status, progress, and date."""
    if obligation.status == "cancelled":
        return "cancelled"
    if obligation.status == "superseded":
        return "superseded"
    if obligation.progress_status == "verified":
        return "completed"
    if obligation.due_date is None:
        return "none"
    ref = today or date.today()
    if obligation.due_date < ref:
        return "overdue"
    if obligation.due_date <= ref + timedelta(days=due_soon_days):
        return "due_soon"
    return "upcoming"


def _to_obligation_read(
    obligation: Obligation, *, today: date | None = None, due_soon_days: int = 7
) -> ObligationRead:
    data = {
        "id": obligation.id,
        "asset_id": obligation.asset_id,
        "schedule_id": obligation.schedule_id,
        "title": obligation.title,
        "description": obligation.description,
        "obligation_type": obligation.obligation_type,
        "status": obligation.status,
        "progress_status": obligation.progress_status,
        "occurrence_date": obligation.occurrence_date,
        "due_date": obligation.due_date,
        "due_state": derive_due_state(obligation, today=today, due_soon_days=due_soon_days),
        "amount": obligation.amount,
        "currency": obligation.currency,
        "source_type": obligation.source_type,
        "confidence": obligation.confidence,
        "completed_at": obligation.completed_at,
        "supersedes_obligation_id": obligation.supersedes_obligation_id,
        "created_at": obligation.created_at,
        "updated_at": obligation.updated_at,
    }
    return ObligationRead.model_validate(data)


def _get_owned_obligation(session: Session, user_id: UUID, obligation_id: UUID) -> Obligation:
    row = session.scalar(
        select(Obligation).where(Obligation.id == obligation_id, Obligation.user_id == user_id)
    )
    if row is None:
        raise AppError("not_found", "Obligation not found.", status_code=404)
    return row


def _verify_optional_asset(session: Session, user_id: UUID, asset_id: UUID | None) -> None:
    if asset_id is None:
        return
    found = session.scalar(select(Asset.id).where(Asset.id == asset_id, Asset.user_id == user_id))
    if found is None:
        raise AppError("not_found", "Asset not found.", status_code=404)


def create_obligation(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    payload: ObligationCreate,
    due_soon_days: int = 7,
) -> ObligationRead:
    with database_transaction(sessions) as session:
        _verify_optional_asset(session, user_id, payload.asset_id)
        currency = payload.currency.upper() if payload.currency else None
        obligation = Obligation(
            user_id=user_id,
            asset_id=payload.asset_id,
            title=payload.title,
            description=payload.description,
            obligation_type=payload.obligation_type,
            status=payload.status,
            progress_status="open",
            due_date=payload.due_date,
            amount=payload.amount,
            currency=currency,
            source_type="manual",
        )
        session.add(obligation)
        session.flush()
        for doc_id in dict.fromkeys(payload.document_ids):
            doc = session.scalar(
                select(Document.id).where(Document.id == doc_id, Document.user_id == user_id)
            )
            if doc is None:
                raise AppError("not_found", "Linked document not found.", status_code=404)
            session.add(
                ObligationDocument(
                    obligation_id=obligation.id,
                    document_id=doc_id,
                    user_id=user_id,
                    relationship_type="source",
                )
            )
        record_audit(
            session,
            user_id=user_id,
            entity_type="obligation",
            entity_id=obligation.id,
            action="obligation.created",
            metadata={"source_type": "manual", "status": obligation.status},
        )
        return _to_obligation_read(obligation, due_soon_days=due_soon_days)


def list_obligations(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    offset: int = 0,
    limit: int = 25,
    status: str | None = None,
    progress_status: str | None = None,
    obligation_type: str | None = None,
    query: str | None = None,
    due_soon_days: int = 7,
) -> tuple[list[ObligationRead], int]:
    filters = [Obligation.user_id == user_id]
    if status:
        filters.append(Obligation.status == status)
    if progress_status:
        filters.append(Obligation.progress_status == progress_status)
    if obligation_type:
        filters.append(Obligation.obligation_type == obligation_type)
    if query and query.strip():
        pattern = f"%{query.strip()}%"
        filters.append(or_(Obligation.title.ilike(pattern), Obligation.description.ilike(pattern)))
    with database_transaction(sessions) as session:
        total = int(
            session.scalar(select(func.count()).select_from(Obligation).where(*filters)) or 0
        )
        rows = list(
            session.scalars(
                select(Obligation)
                .where(*filters)
                .order_by(Obligation.due_date.asc().nulls_last(), Obligation.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return [_to_obligation_read(r, due_soon_days=due_soon_days) for r in rows], total


def get_obligation(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    obligation_id: UUID,
    due_soon_days: int = 7,
) -> ObligationRead:
    with database_transaction(sessions) as session:
        return _to_obligation_read(
            _get_owned_obligation(session, user_id, obligation_id), due_soon_days=due_soon_days
        )


def update_obligation(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    obligation_id: UUID,
    payload: ObligationUpdate,
    due_soon_days: int = 7,
) -> ObligationRead:
    with database_transaction(sessions) as session:
        obligation = _get_owned_obligation(session, user_id, obligation_id)
        if obligation.status == "superseded":
            raise AppError(
                "obligation_superseded",
                "Superseded obligations are historical and cannot be edited.",
                status_code=409,
            )
        if "asset_id" in payload.model_fields_set:
            _verify_optional_asset(session, user_id, payload.asset_id)
            obligation.asset_id = payload.asset_id
        if "title" in payload.model_fields_set and payload.title is not None:
            obligation.title = payload.title
        if "obligation_type" in payload.model_fields_set and payload.obligation_type is not None:
            obligation.obligation_type = payload.obligation_type
        if "description" in payload.model_fields_set:
            obligation.description = payload.description
        # Editing due_date never mutates occurrence_date (preserving revision 0003 identity).
        if "due_date" in payload.model_fields_set:
            obligation.due_date = payload.due_date
        if "amount" in payload.model_fields_set:
            obligation.amount = payload.amount
        if "currency" in payload.model_fields_set:
            obligation.currency = payload.currency.upper() if payload.currency else None
        if "progress_status" in payload.model_fields_set and payload.progress_status is not None:
            obligation.progress_status = payload.progress_status
            if payload.progress_status == "verified" and obligation.completed_at is None:
                obligation.completed_at = datetime.now(UTC)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="obligation",
            entity_id=obligation.id,
            action="obligation.updated",
            metadata={"fields": sorted(payload.model_fields_set)},
        )
        return _to_obligation_read(obligation, due_soon_days=due_soon_days)


def cancel_obligation(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    obligation_id: UUID,
    due_soon_days: int = 7,
) -> ObligationRead:
    with database_transaction(sessions) as session:
        obligation = _get_owned_obligation(session, user_id, obligation_id)
        if obligation.status == "superseded":
            raise AppError(
                "obligation_superseded",
                "Cannot cancel a superseded obligation.",
                status_code=409,
            )
        obligation.status = "cancelled"
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="obligation",
            entity_id=obligation.id,
            action="obligation.cancelled",
        )
        return _to_obligation_read(obligation, due_soon_days=due_soon_days)


def supersede_obligation(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    obligation_id: UUID,
    payload: ObligationSupersedeRequest,
    due_soon_days: int = 7,
) -> ObligationRead:
    """Supersede an obligation while preserving its schedule occurrence identity."""
    with database_transaction(sessions) as session:
        previous = _get_owned_obligation(session, user_id, obligation_id)
        if previous.status == "superseded":
            raise AppError(
                "already_superseded",
                "This obligation has already been superseded.",
                status_code=409,
            )
        previous.status = "superseded"
        session.flush()
        successor = Obligation(
            user_id=user_id,
            asset_id=previous.asset_id,
            schedule_id=previous.schedule_id,
            occurrence_date=previous.occurrence_date,
            title=payload.title if payload.title is not None else previous.title,
            description=(
                payload.description
                if "description" in payload.model_fields_set
                else previous.description
            ),
            obligation_type=(
                payload.obligation_type
                if payload.obligation_type is not None
                else previous.obligation_type
            ),
            status="active",
            progress_status="open",
            due_date=payload.due_date
            if "due_date" in payload.model_fields_set
            else previous.due_date,
            amount=payload.amount if "amount" in payload.model_fields_set else previous.amount,
            currency=(
                payload.currency.upper()
                if "currency" in payload.model_fields_set and payload.currency
                else (None if "currency" in payload.model_fields_set else previous.currency)
            ),
            source_type=previous.source_type,
            supersedes_obligation_id=previous.id,
        )
        session.add(successor)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="obligation",
            entity_id=successor.id,
            action="obligation.superseded",
            metadata={"supersedes_obligation_id": str(previous.id)},
        )
        return _to_obligation_read(successor, due_soon_days=due_soon_days)


def list_suggestions(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    offset: int = 0,
    limit: int = 25,
    status: str | None = None,
    document_id: UUID | None = None,
) -> tuple[list[ObligationSuggestionRead], int]:
    filters = [ObligationSuggestion.user_id == user_id]
    if status:
        filters.append(ObligationSuggestion.status == status)
    if document_id is not None:
        filters.append(ObligationSuggestion.document_id == document_id)
    with database_transaction(sessions) as session:
        total = int(
            session.scalar(select(func.count()).select_from(ObligationSuggestion).where(*filters))
            or 0
        )
        rows = list(
            session.scalars(
                select(ObligationSuggestion)
                .where(*filters)
                .order_by(ObligationSuggestion.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return [ObligationSuggestionRead.model_validate(r) for r in rows], total


def accept_suggestion(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    suggestion_id: UUID,
    payload: SuggestionAcceptRequest | None = None,
    due_soon_days: int = 7,
) -> ObligationRead:
    with database_transaction(sessions) as session:
        suggestion = session.scalar(
            select(ObligationSuggestion)
            .where(
                ObligationSuggestion.id == suggestion_id,
                ObligationSuggestion.user_id == user_id,
            )
            .with_for_update()
        )
        if suggestion is None:
            raise AppError("not_found", "Obligation suggestion not found.", status_code=404)
        if suggestion.status != "pending":
            raise AppError(
                "suggestion_already_reviewed",
                f"Suggestion is already '{suggestion.status}'.",
                status_code=409,
            )
        asset_id = payload.asset_id if payload else None
        _verify_optional_asset(session, user_id, asset_id)
        candidate_due = suggestion.candidate_due_date
        candidate_amount = suggestion.candidate_amount
        candidate_currency = suggestion.currency
        if suggestion.obligation_type == "electricity_bill" and suggestion.extraction_run_id:
            fields = list(
                session.scalars(
                    select(ExtractedField).where(
                        ExtractedField.extraction_run_id == suggestion.extraction_run_id
                    )
                )
            )
            candidate_due, candidate_amount, candidate_currency = bill_payment_values(fields)
            suggestion.candidate_due_date = candidate_due
            suggestion.candidate_amount = candidate_amount
            suggestion.currency = candidate_currency
        currency = (
            payload.currency.upper()
            if payload and payload.currency
            else (candidate_currency.upper() if candidate_currency else None)
        )
        obligation = Obligation(
            user_id=user_id,
            asset_id=asset_id,
            title=payload.title if payload and payload.title else suggestion.title,
            obligation_type=(
                payload.obligation_type
                if payload and payload.obligation_type
                else suggestion.obligation_type
            ),
            status="active",
            progress_status="open",
            due_date=(
                payload.due_date
                if payload and "due_date" in payload.model_fields_set
                else candidate_due
            ),
            amount=(
                payload.amount
                if payload and "amount" in payload.model_fields_set
                else candidate_amount
            ),
            currency=currency,
            source_type="document",
            confidence=suggestion.confidence,
        )
        session.add(obligation)
        session.flush()
        session.add(
            ObligationDocument(
                obligation_id=obligation.id,
                document_id=suggestion.document_id,
                user_id=user_id,
                relationship_type="source",
            )
        )
        if suggestion.obligation_type == "electricity_bill":
            session.add(
                Action(
                    user_id=user_id,
                    obligation_id=obligation.id,
                    title="Pay electricity bill",
                    due_date=obligation.due_date,
                    status="todo",
                    position=0,
                )
            )
            if obligation.due_date is not None:
                settings = session.get(UserSettings, user_id)
                zone = ZoneInfo(settings.timezone if settings else "Asia/Kolkata")
                scheduled = datetime.combine(obligation.due_date, time(9), zone).astimezone(UTC)
                if scheduled > datetime.now(UTC):
                    key = _reminder_dedupe_key(obligation.id, scheduled, "in_app")
                    reminder = Reminder(
                        user_id=user_id,
                        obligation_id=obligation.id,
                        scheduled_at=scheduled,
                        channel="in_app",
                        status="scheduled",
                        dedupe_key=key,
                    )
                    session.add(reminder)
                    session.flush()
                    enqueue_job(
                        session,
                        job_type="dispatch_reminder",
                        user_id=user_id,
                        payload={"reminder_id": str(reminder.id)},
                        dedupe_key=f"job:{key}",
                        available_at=scheduled,
                    )
        suggestion.status = "accepted"
        suggestion.resolved_obligation_id = obligation.id
        suggestion.reviewed_at = datetime.now(UTC)
        record_audit(
            session,
            user_id=user_id,
            entity_type="obligation_suggestion",
            entity_id=suggestion.id,
            action="suggestion.accepted",
            metadata={"obligation_id": str(obligation.id)},
        )
        return _to_obligation_read(obligation, due_soon_days=due_soon_days)


def reject_suggestion(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    suggestion_id: UUID,
) -> ObligationSuggestionRead:
    with database_transaction(sessions) as session:
        suggestion = session.scalar(
            select(ObligationSuggestion).where(
                ObligationSuggestion.id == suggestion_id,
                ObligationSuggestion.user_id == user_id,
            )
        )
        if suggestion is None:
            raise AppError("not_found", "Obligation suggestion not found.", status_code=404)
        if suggestion.status != "pending":
            raise AppError(
                "suggestion_already_reviewed",
                f"Suggestion is already '{suggestion.status}'.",
                status_code=409,
            )
        suggestion.status = "rejected"
        suggestion.reviewed_at = datetime.now(UTC)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="obligation_suggestion",
            entity_id=suggestion.id,
            action="suggestion.rejected",
        )
        return ObligationSuggestionRead.model_validate(suggestion)


def create_schedule(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    payload: ObligationScheduleCreate,
) -> ObligationScheduleRead:
    try:
        ZoneInfo(payload.timezone)
    except ZoneInfoNotFoundError as exc:
        raise AppError(
            "invalid_timezone",
            f"Unknown IANA timezone '{payload.timezone}'.",
            status_code=422,
        ) from exc
    if payload.end_date is not None and payload.end_date < payload.anchor_date:
        raise AppError(
            "invalid_date_range",
            "End date cannot be earlier than anchor date.",
            status_code=422,
        )
    with database_transaction(sessions) as session:
        schedule = ObligationSchedule(
            user_id=user_id,
            title=payload.title,
            frequency=payload.frequency,
            interval_count=payload.interval_count,
            anchor_date=payload.anchor_date,
            next_due_date=payload.anchor_date,
            end_date=payload.end_date,
            timezone=payload.timezone,
            is_active=payload.is_active,
        )
        session.add(schedule)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="obligation_schedule",
            entity_id=schedule.id,
            action="schedule.created",
            metadata={"frequency": schedule.frequency, "interval_count": schedule.interval_count},
        )
        return ObligationScheduleRead.model_validate(schedule)


def list_schedules(
    sessions: sessionmaker[Session], *, user_id: UUID
) -> list[ObligationScheduleRead]:
    with database_transaction(sessions) as session:
        rows = list(
            session.scalars(
                select(ObligationSchedule)
                .where(ObligationSchedule.user_id == user_id)
                .order_by(
                    ObligationSchedule.next_due_date.asc(), ObligationSchedule.created_at.desc()
                )
            )
        )
        return [ObligationScheduleRead.model_validate(r) for r in rows]


def update_schedule(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    schedule_id: UUID,
    payload: ObligationScheduleUpdate,
) -> ObligationScheduleRead:
    with database_transaction(sessions) as session:
        schedule = session.scalar(
            select(ObligationSchedule).where(
                ObligationSchedule.id == schedule_id,
                ObligationSchedule.user_id == user_id,
            )
        )
        if schedule is None:
            raise AppError("not_found", "Obligation schedule not found.", status_code=404)
        if "title" in payload.model_fields_set and payload.title is not None:
            schedule.title = payload.title
        if "end_date" in payload.model_fields_set:
            if payload.end_date is not None and payload.end_date < schedule.anchor_date:
                raise AppError(
                    "invalid_date_range",
                    "End date cannot be earlier than anchor date.",
                    status_code=422,
                )
            schedule.end_date = payload.end_date
        if "is_active" in payload.model_fields_set and payload.is_active is not None:
            schedule.is_active = payload.is_active
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="obligation_schedule",
            entity_id=schedule.id,
            action="schedule.updated",
        )
        return ObligationScheduleRead.model_validate(schedule)


def generate_schedule_occurrences(
    session: Session,
    *,
    user_id: UUID,
    schedule_id: UUID,
    until_date: date,
    obligation_type: str = "recurring",
) -> ScheduleGenerateResponse:
    """Transactionally materialize recurring occurrences up to until_date."""
    stmt = select(ObligationSchedule).where(
        ObligationSchedule.id == schedule_id,
        ObligationSchedule.user_id == user_id,
    )
    if session.get_bind().dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    schedule = session.scalar(stmt)
    if schedule is None:
        raise AppError("not_found", "Obligation schedule not found.", status_code=404)
    if schedule.frequency == "custom":
        raise AppError(
            "custom_recurrence_unsupported",
            "Custom recurrence rules require a defined calendar contract.",
            status_code=422,
        )
    if not schedule.is_active:
        return ScheduleGenerateResponse(
            schedule_id=schedule.id,
            created_count=0,
            created_ids=[],
            next_due_date=schedule.next_due_date,
        )

    existing_dates = set(
        session.scalars(
            select(Obligation.occurrence_date).where(
                Obligation.schedule_id == schedule.id,
                Obligation.status != "superseded",
                Obligation.occurrence_date.is_not(None),
            )
        )
    )
    freq = cast(Frequency, schedule.frequency)
    cursor = schedule.next_due_date
    effective_end = (
        min(until_date, schedule.end_date) if schedule.end_date is not None else until_date
    )
    created_ids: list[UUID] = []
    # Cap per-call generation to avoid accidental runaway loops.
    max_occurrences = 200
    while len(created_ids) < max_occurrences:
        candidate = next_occurrence(
            schedule.anchor_date,
            freq,
            schedule.interval_count,
            cursor,
            end_date=effective_end,
        )
        if candidate is None:
            break
        if candidate not in existing_dates:
            obligation = Obligation(
                user_id=user_id,
                schedule_id=schedule.id,
                occurrence_date=candidate,
                due_date=candidate,
                title=schedule.title,
                obligation_type=obligation_type,
                status="active",
                progress_status="open",
                source_type="recurring",
            )
            session.add(obligation)
            session.flush()
            created_ids.append(obligation.id)
            existing_dates.add(candidate)
        cursor = candidate + timedelta(days=1)

    following = next_occurrence(
        schedule.anchor_date,
        freq,
        schedule.interval_count,
        cursor,
        end_date=schedule.end_date,
    )
    if following is not None:
        schedule.next_due_date = following
    elif created_ids:
        schedule.next_due_date = cursor
    session.flush()
    record_audit(
        session,
        user_id=user_id,
        entity_type="obligation_schedule",
        entity_id=schedule.id,
        action="schedule.occurrences_generated",
        metadata={"created_count": len(created_ids), "until_date": until_date.isoformat()},
    )
    return ScheduleGenerateResponse(
        schedule_id=schedule.id,
        created_count=len(created_ids),
        created_ids=created_ids,
        next_due_date=schedule.next_due_date,
    )

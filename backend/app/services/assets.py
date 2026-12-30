"""Asset management and document linking service."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.errors import AppError
from app.models.documents import Document
from app.models.obligations import Asset, AssetDocument
from app.schemas.assets import (
    AssetCreate,
    AssetDetailRead,
    AssetRead,
    AssetUpdate,
    LinkedDocumentRead,
)
from app.services.audit import record_audit
from app.services.database import database_transaction


def _get_owned_asset(session: Session, user_id: UUID, asset_id: UUID) -> Asset:
    asset = session.scalar(select(Asset).where(Asset.id == asset_id, Asset.user_id == user_id))
    if asset is None:
        raise AppError("not_found", "Asset not found.", status_code=404)
    return asset


def _to_asset_detail(session: Session, user_id: UUID, asset: Asset) -> AssetDetailRead:
    rows = session.execute(
        select(AssetDocument, Document)
        .join(Document, Document.id == AssetDocument.document_id)
        .where(
            AssetDocument.asset_id == asset.id,
            AssetDocument.user_id == user_id,
            Document.user_id == user_id,
        )
        .order_by(AssetDocument.created_at.desc())
    ).all()
    linked = [
        LinkedDocumentRead(
            document_id=doc.id,
            title=doc.title,
            document_type=doc.document_type,
            status=doc.status,
            relationship_type=link.relationship_type,
            linked_at=link.created_at,
        )
        for link, doc in rows
    ]
    base = AssetRead.model_validate(asset)
    return AssetDetailRead(**base.model_dump(), documents=linked)


def create_asset(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    payload: AssetCreate,
) -> AssetDetailRead:
    with database_transaction(sessions) as session:
        asset = Asset(
            user_id=user_id,
            name=payload.name,
            asset_type=payload.asset_type,
            description=payload.description,
            attributes=payload.attributes,
            status=payload.status,
        )
        session.add(asset)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="asset",
            entity_id=asset.id,
            action="asset.created",
            metadata={"asset_type": asset.asset_type},
        )
        return _to_asset_detail(session, user_id, asset)


def list_assets(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    offset: int = 0,
    limit: int = 25,
    asset_type: str | None = None,
    status: str | None = None,
    query: str | None = None,
) -> tuple[list[AssetRead], int]:
    filters = [Asset.user_id == user_id]
    if asset_type:
        filters.append(Asset.asset_type == asset_type)
    if status:
        filters.append(Asset.status == status)
    if query and query.strip():
        pattern = f"%{query.strip()}%"
        filters.append(or_(Asset.name.ilike(pattern), Asset.description.ilike(pattern)))
    with database_transaction(sessions) as session:
        total = int(session.scalar(select(func.count()).select_from(Asset).where(*filters)) or 0)
        rows = list(
            session.scalars(
                select(Asset)
                .where(*filters)
                .order_by(Asset.updated_at.desc(), Asset.id.desc())
                .offset(offset)
                .limit(limit)
            )
        )
        return [AssetRead.model_validate(row) for row in rows], total


def get_asset_detail(
    sessions: sessionmaker[Session], *, user_id: UUID, asset_id: UUID
) -> AssetDetailRead:
    with database_transaction(sessions) as session:
        asset = _get_owned_asset(session, user_id, asset_id)
        return _to_asset_detail(session, user_id, asset)


def update_asset(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    asset_id: UUID,
    payload: AssetUpdate,
) -> AssetDetailRead:
    with database_transaction(sessions) as session:
        asset = _get_owned_asset(session, user_id, asset_id)
        if "name" in payload.model_fields_set and payload.name is not None:
            asset.name = payload.name
        if "asset_type" in payload.model_fields_set and payload.asset_type is not None:
            asset.asset_type = payload.asset_type
        if "description" in payload.model_fields_set:
            asset.description = payload.description
        if "attributes" in payload.model_fields_set and payload.attributes is not None:
            asset.attributes = payload.attributes
        if "status" in payload.model_fields_set and payload.status is not None:
            asset.status = payload.status
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="asset",
            entity_id=asset.id,
            action="asset.updated",
            metadata={"fields": sorted(payload.model_fields_set)},
        )
        return _to_asset_detail(session, user_id, asset)


def link_document_to_asset(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    asset_id: UUID,
    document_id: UUID,
    relationship_type: str,
) -> AssetDetailRead:
    with database_transaction(sessions) as session:
        asset = _get_owned_asset(session, user_id, asset_id)
        doc = session.scalar(
            select(Document).where(Document.id == document_id, Document.user_id == user_id)
        )
        if doc is None:
            raise AppError("not_found", "Document not found.", status_code=404)
        existing = session.get(AssetDocument, (asset.id, doc.id))
        if existing is not None:
            existing.relationship_type = relationship_type
        else:
            session.add(
                AssetDocument(
                    asset_id=asset.id,
                    document_id=doc.id,
                    user_id=user_id,
                    relationship_type=relationship_type,
                )
            )
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="asset",
            entity_id=asset.id,
            action="asset.document_linked",
            metadata={"document_id": str(doc.id), "relationship_type": relationship_type},
        )
        return _to_asset_detail(session, user_id, asset)


def unlink_document_from_asset(
    sessions: sessionmaker[Session],
    *,
    user_id: UUID,
    asset_id: UUID,
    document_id: UUID,
) -> AssetDetailRead:
    with database_transaction(sessions) as session:
        asset = _get_owned_asset(session, user_id, asset_id)
        existing = session.get(AssetDocument, (asset.id, document_id))
        if existing is None or existing.user_id != user_id:
            raise AppError("not_found", "Asset-document link not found.", status_code=404)
        session.delete(existing)
        session.flush()
        record_audit(
            session,
            user_id=user_id,
            entity_type="asset",
            entity_id=asset.id,
            action="asset.document_unlinked",
            metadata={"document_id": str(document_id)},
        )
        return _to_asset_detail(session, user_id, asset)

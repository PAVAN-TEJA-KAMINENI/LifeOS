"""Asset endpoints under /api/v1/assets."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUser, SessionFactory
from app.schemas.assets import (
    AssetCreate,
    AssetDetailRead,
    AssetDocumentLinkRequest,
    AssetRead,
    AssetUpdate,
)
from app.schemas.common import PageResponse
from app.services.assets import (
    create_asset,
    get_asset_detail,
    link_document_to_asset,
    list_assets,
    unlink_document_from_asset,
    update_asset,
)

router = APIRouter(prefix="/api/v1/assets", tags=["assets"])


@router.get("", response_model=PageResponse[AssetRead])
def get_assets(
    current_user: CurrentUser,
    sessions: SessionFactory,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    asset_type: str | None = None,
    status: str | None = None,
    q: str | None = None,
) -> PageResponse[AssetRead]:
    items, total = list_assets(
        sessions,
        user_id=current_user.id,
        offset=offset,
        limit=limit,
        asset_type=asset_type,
        status=status,
        query=q,
    )
    return PageResponse(items=items, total=total, offset=offset, limit=limit)


@router.post("", response_model=AssetDetailRead, status_code=201)
def post_asset(
    payload: AssetCreate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> AssetDetailRead:
    return create_asset(sessions, user_id=current_user.id, payload=payload)


@router.get("/{asset_id}", response_model=AssetDetailRead)
def get_asset(
    asset_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> AssetDetailRead:
    return get_asset_detail(sessions, user_id=current_user.id, asset_id=asset_id)


@router.patch("/{asset_id}", response_model=AssetDetailRead)
def patch_asset(
    asset_id: UUID,
    payload: AssetUpdate,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> AssetDetailRead:
    return update_asset(sessions, user_id=current_user.id, asset_id=asset_id, payload=payload)


@router.post("/{asset_id}/documents/{document_id}", response_model=AssetDetailRead, status_code=201)
def link_asset_document(
    asset_id: UUID,
    document_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
    payload: AssetDocumentLinkRequest | None = None,
) -> AssetDetailRead:
    relationship_type = payload.relationship_type if payload else "supporting"
    return link_document_to_asset(
        sessions,
        user_id=current_user.id,
        asset_id=asset_id,
        document_id=document_id,
        relationship_type=relationship_type,
    )


@router.delete("/{asset_id}/documents/{document_id}", response_model=AssetDetailRead)
def unlink_asset_document(
    asset_id: UUID,
    document_id: UUID,
    current_user: CurrentUser,
    sessions: SessionFactory,
) -> AssetDetailRead:
    return unlink_document_from_asset(
        sessions,
        user_id=current_user.id,
        asset_id=asset_id,
        document_id=document_id,
    )

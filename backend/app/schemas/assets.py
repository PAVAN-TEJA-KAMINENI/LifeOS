"""Asset and asset-document link schemas."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

AssetName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
AssetType = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
AssetStatus = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
RelationshipType = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=48)
]


class AssetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: AssetName
    asset_type: AssetType
    description: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    status: AssetStatus = "active"


class AssetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: AssetName | None = None
    asset_type: AssetType | None = None
    description: str | None = None
    attributes: dict[str, Any] | None = None
    status: AssetStatus | None = None


class AssetDocumentLinkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    relationship_type: RelationshipType = "supporting"


class LinkedDocumentRead(BaseModel):
    document_id: UUID
    title: str
    document_type: str | None
    status: str
    relationship_type: str
    linked_at: datetime


class AssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    asset_type: str
    description: str | None
    attributes: dict[str, Any]
    status: str
    created_at: datetime
    updated_at: datetime


class AssetDetailRead(AssetRead):
    documents: list[LinkedDocumentRead]

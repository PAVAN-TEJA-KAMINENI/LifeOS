"""Shared API response schemas."""

from pydantic import BaseModel


class PageResponse[T](BaseModel):
    items: list[T]
    total: int
    offset: int
    limit: int


class MessageResponse(BaseModel):
    message: str

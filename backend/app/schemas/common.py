"""Shared schema primitives: pagination envelope, user reference and type helpers."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Annotated, Any, Generic, TypeVar

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer

T = TypeVar("T")


def _to_str_or_none(value: Any) -> str | None:
    return None if value is None else str(value)


def _utc_iso(value: datetime) -> str:
    """Serialize datetimes as ISO-8601 UTC with ``Z`` suffix."""
    from datetime import timezone
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


IpStr = Annotated[str | None, BeforeValidator(_to_str_or_none)]
UtcDatetime = Annotated[datetime, PlainSerializer(_utc_iso, return_type=str, when_used="json")]


class ORMModel(BaseModel):
    """Base schema allowing construction from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    """Paginated list envelope."""

    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int

    @classmethod
    def build(cls, items: list[Any], total: int, page: int, page_size: int) -> "Page[Any]":
        """Create a page computing the number of pages."""
        return cls(items=items, total=total, page=page, page_size=page_size,
                   pages=math.ceil(total / page_size) if total else 0)


class PageParams(BaseModel):
    """Validated pagination parameters."""

    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=200)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class UserRef(ORMModel):
    """Compact user reference."""

    id: int
    username: str
    full_name: str


class MessageResponse(BaseModel):
    """Generic message payload."""

    message: str


class CountResponse(BaseModel):
    """Generic counter payload."""

    count: int

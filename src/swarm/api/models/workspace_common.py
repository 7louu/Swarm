from __future__ import annotations

import uuid
from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, ConfigDict

ItemT = TypeVar("ItemT")


class OwnerSummary(BaseModel):
    """Lightweight owner representation embedded in admin list responses."""

    id: uuid.UUID
    email: str
    display_name: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel, Generic[ItemT]):
    """Standard pagination envelope for list endpoints."""

    items: list[ItemT]
    total: int
    page: int
    page_size: int
    has_more: bool


class SortOrder:
    ASC = "asc"
    DESC = "desc"

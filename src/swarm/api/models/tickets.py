from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from swarm.api.models.workspace_common import OwnerSummary, PaginatedResponse
from swarm.database.models.ticket import TicketPriority, TicketStatus


class TicketResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    title: str
    description: Optional[str] = None
    status: TicketStatus
    priority: TicketPriority
    assigned_to: Optional[str] = None
    due_date: Optional[date] = None
    tags: list[str] = []
    created_at: datetime
    updated_at: datetime
    owner: Optional[OwnerSummary] = None
    model_config = ConfigDict(from_attributes=True)


class TicketListResponse(PaginatedResponse[TicketResponse]):
    pass


class UpdateTicketRequest(BaseModel):
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    assigned_to: Optional[str] = None
    notes_to_append: Optional[str] = None

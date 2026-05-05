from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from swarm.database.repositories.ticket_repository import TicketPriority, TicketStatus


class TicketResponse(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    status: TicketStatus
    priority: TicketPriority
    assigned_to: Optional[str] = None
    due_date: Optional[date] = None
    tags: list[str] = []
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TicketListResponse(BaseModel):
    items: list[TicketResponse]
    next_cursor: Optional[str] = None
    has_more: bool = False


class UpdateTicketRequest(BaseModel):
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    notes_to_append: Optional[str] = None


class CreateTicketRequest(BaseModel):
    title: str
    description: str
    priority: TicketPriority = TicketPriority.MEDIUM


class IntegrationRequiredResponse(BaseModel):
    error: str = "integration_required"
    provider: str = "hubspot"
    message: str

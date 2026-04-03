from pydantic import BaseModel, ConfigDict
from datetime import datetime
from typing import Optional
import uuid
from swarm.database.models.company_event import EventType, EventPriority, EventStatus

class CreateEvent(BaseModel):
    type: EventType
    title: str
    description: str
    source_url: Optional[str] = None
    priority: EventPriority = EventPriority.MEDIUM

class EventResponse(BaseModel):
    id: uuid.UUID
    type: EventType
    title: str
    description: str
    source_url: Optional[str] = None
    priority: EventPriority
    status: EventStatus
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

class UpdateEvent(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    source_url: Optional[str] = None
    priority: Optional[EventPriority] = None
    status: Optional[EventStatus] = None
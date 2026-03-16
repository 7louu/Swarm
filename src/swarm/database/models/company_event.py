from sqlmodel import Field, SQLModel
from enum import Enum
from datetime import datetime
from typing import Optional
import uuid

class EventType(Enum):
    PRD = "product"
    CNT = "content"
    PPL = "people"
    BUS = "business"
    EVT = "event"
    MLS = "milestone"

class EventPriority(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

class EventStatus(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    IN_PROGRESS = "in_progress"
    POSTED = "posted"
    FAILED = "failed"

class CompanyEvent(SQLModel, table=True):
    __tablename__= "company_event"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    type: EventType
    title: str
    description: Optional[str]
    source_url: Optional[str]
    priority: EventPriority = EventPriority.MEDIUM
    status: EventStatus = EventStatus.PENDING
    created_at: datetime
    updated_at: datetime
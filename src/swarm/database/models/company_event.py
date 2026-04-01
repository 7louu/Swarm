from sqlmodel import SQLModel, Field
from sqlalchemy import text
from enum import Enum
from datetime import datetime, UTC
from typing import Optional
import uuid

class EventType(str, Enum):
    PRD = "product"
    CNT = "content"
    PPL = "people"
    BUS = "business"
    EVT = "event"
    MLS = "milestone"

class EventPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

class EventStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    IN_PROGRESS = "in_progress"
    POSTED = "posted"
    FAILED = "failed"
    DELETED = "deleted"

class CompanyEvent(SQLModel, table=True):
    __tablename__= "company_event"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    type: EventType
    title: str
    description: str
    source_url: Optional[str] = None
    priority: EventPriority = EventPriority.MEDIUM
    status: EventStatus = EventStatus.PENDING
    created_at: datetime = Field(
        sa_column_kwargs = {
            "server_default": text("NOW()")
        }
    )
    updated_at: datetime = Field(
        sa_column_kwargs = {
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(UTC).replace(tzinfo=None)
        }
    )
    deleted_at: Optional[datetime] = Field(
        sa_column_kwargs = {
            "nullable": True
        }
    )
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import text
from sqlmodel import Field, SQLModel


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
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    DELETED = "deleted"


class CompanyEvent(SQLModel, table=True):
    __tablename__ = "company_event"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="user_account.id", index=True)
    type: EventType
    title: str
    description: str
    source_url: Optional[str] = None
    priority: EventPriority = EventPriority.MEDIUM
    status: EventStatus = Field(default=EventStatus.PENDING, index=True)
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )
    deleted_at: Optional[datetime] = Field(sa_column_kwargs={"nullable": True})

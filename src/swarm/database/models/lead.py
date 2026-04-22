import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import text
from sqlmodel import Field, SQLModel


class LeadSource(str, Enum):
    LNKD = "linkedin"
    WEB = "website"
    REF = "referral"
    EVT = "event"
    OTH = "other"


class LeadStatus(str, Enum):
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    CONVERTED = "converted"
    LOST = "lost"


class Lead(SQLModel, table=True):
    __tablename__ = "lead"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="user_account.id", index=True)
    name: str
    email: Optional[str] = Field(default=None, index=True)
    company: Optional[str] = None
    linkedin_url: Optional[str] = None
    phone: Optional[str] = None
    source: LeadSource = Field(default=LeadSource.OTH, index=True)
    status: LeadStatus = Field(default=LeadStatus.NEW, index=True)
    notes: Optional[str] = None
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

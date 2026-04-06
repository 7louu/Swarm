from sqlmodel import SQLModel, Field
from sqlalchemy import text
from enum import Enum
from datetime import datetime, UTC
from typing import Optional
import uuid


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
    name: str
    email: Optional[str] = None
    company: Optional[str] = None
    linkedin_url: Optional[str] = None
    phone: Optional[str] = None
    source: LeadSource = LeadSource.OTH
    status: LeadStatus = LeadStatus.NEW
    notes: Optional[str] = None
    created_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()")
        }
    )
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(UTC).replace(tzinfo=None)
        }
    )

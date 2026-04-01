from sqlmodel import SQLModel, Field
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import Column, text
from enum import Enum
from datetime import datetime, UTC
from typing import Optional
import uuid

class ContentPlatform(str, Enum):
    TWTR = "twitter"
    LNKD = "linkedin"
    FB = "facebook"
    IG = "instagram"
    REDT = "reddit"

class ContentStatus(str, Enum):
    DRAFT = "draft"
    PENDING = "pending_approval"
    APPROVED = "approved"
    IN_PROGRESS = "in_progress"
    REJECTED = "rejected"
    POSTED = "posted"
    FAILED = "failed"

class ContentDraft(SQLModel, table=True):
    __tablename__= "content_draft"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    event_id: uuid.UUID = Field(foreign_key="company_event.id")
    platform: ContentPlatform
    content: str
    hashtags: list[str] = Field(
        sa_column=Column(
            JSONB,
            default=list
        )
    )
    status: ContentStatus = ContentStatus.DRAFT
    rejection_reason: Optional[str] = None
    platform_post_id: Optional[str] = None
    platform_post_url: Optional[str] = None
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
    approved_at: Optional[datetime] = None
    posted_at: Optional[datetime] = None
    generation_metadata: dict = Field(
        sa_column=Column(
            JSONB,
            default=dict
        )
    )
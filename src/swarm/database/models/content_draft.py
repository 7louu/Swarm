import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import Column, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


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
    __tablename__ = "content_draft"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="user_account.id", index=True)
    event_id: Optional[uuid.UUID] = Field(default=None, foreign_key="company_event.id", index=True, nullable=True)
    platform: ContentPlatform = Field(index=True)
    content: str
    hashtags: list[str] = Field(sa_column=Column(JSONB, default=list))
    status: ContentStatus = Field(default=ContentStatus.DRAFT, index=True)
    rejection_reason: Optional[str] = None
    platform_post_id: Optional[str] = None
    platform_post_url: Optional[str] = None
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )
    approved_at: Optional[datetime] = None
    posted_at: Optional[datetime] = None
    generation_metadata: dict = Field(sa_column=Column(JSONB, default=dict))

from sqlmodel import Field, SQLModel
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import column
from enum import Enum
from datetime import datetime
from typing import Optional
import uuid

class ContentPlatform(Enum):
    TWTR = "twitter"
    LNKD = "linkedin"
    FB = "facebook"
    IG = "instagram"
    REDT = "reddit"

class ContentStatus(Enum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    POSTED = "posted"
    FAILED = "failed"

class ContentDraft(SQLModel, table=True):
    __tablename__= "content_draft"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    event_id: uuid.UUID = Field(foreign_key="company_event.id")
    platform: ContentPlatform
    content: str
    hashtags: list[str] = Field(
        default_factory=list,
        sa_column=column(
            JSONB,
            default=[]
        )
    )
    status: ContentStatus
    rejection_reason: Optional[str]
    platform_post_id: Optional[str]
    platform_post_url: Optional[str]
    created_at: datetime
    updated_at: datetime
    approved_at: datetime
    posted_at: datetime
    metadata: dict = Field(
        default_factory=dict,
        sa_column=column(
            JSONB,
            default={}
        )
    )
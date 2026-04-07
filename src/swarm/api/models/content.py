import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from swarm.database.models.content_draft import ContentPlatform, ContentStatus


class ContentRequest(BaseModel):
    event_id: uuid.UUID
    platform: ContentPlatform


# What the client gets back immediately after requesting content generation
class ContentResponse(BaseModel):
    job_id: str
    event_id: uuid.UUID
    status: str


# What we retrieve from the database when fetching content drafts for an event
class ContentDraftResponse(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    platform: ContentPlatform
    content: str
    hashtags: list[str]
    status: ContentStatus
    rejection_reason: Optional[str] = None
    platform_post_id: Optional[str] = None
    platform_post_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    approved_at: Optional[datetime] = None
    posted_at: Optional[datetime] = None
    generation_metadata: dict
    model_config = ConfigDict(from_attributes=True)

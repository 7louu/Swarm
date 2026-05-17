import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from swarm.api.models.workspace_common import OwnerSummary, PaginatedResponse
from swarm.database.models.content_draft import ContentPlatform, ContentStatus


class ContentDraftResponse(BaseModel):
    id: uuid.UUID
    owner_id: Optional[uuid.UUID] = None
    event_id: Optional[uuid.UUID] = None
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
    owner: Optional[OwnerSummary] = None
    model_config = ConfigDict(from_attributes=True)


class ContentDraftListResponse(PaginatedResponse[ContentDraftResponse]):
    pass


class RejectDraftRequest(BaseModel):
    rejection_reason: Optional[str] = None

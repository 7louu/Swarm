from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from swarm.database.models.user import AuthProvider, UserRole


class AdminUserResponse(BaseModel):
    id: uuid.UUID
    email: str
    display_name: Optional[str] = None
    role: UserRole
    is_active: bool
    email_verified: bool
    auth_provider: AuthProvider
    avatar_seed: str
    avatar_style: str
    last_seen_at: Optional[datetime] = None
    created_at: datetime
    deleted_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class AdminUserListResponse(BaseModel):
    items: list[AdminUserResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


class AdminUserUpdateRequest(BaseModel):
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class AdminUserActionResponse(BaseModel):
    status: str = Field(default="ok")


class AnalyticsOverviewResponse(BaseModel):
    users_total: int
    users_active_7d: int
    messages_7d: int
    tool_calls_7d: int
    open_tickets: int
    pending_drafts: int


class MessagesSeriesPoint(BaseModel):
    day: str  # ISO date (YYYY-MM-DD)
    agent: str
    count: int


class MessagesSeriesResponse(BaseModel):
    window: str
    agents: list[str]
    points: list[MessagesSeriesPoint]


class ToolUsageRow(BaseModel):
    tool_name: str
    total: int
    success: int
    failure: int
    success_rate: float
    avg_latency_ms: int


class ToolsAnalyticsResponse(BaseModel):
    window: str
    tools: list[ToolUsageRow]


class StatusBreakdown(BaseModel):
    entity: str
    items: list[dict[str, int | str]]


class ArtifactsAnalyticsResponse(BaseModel):
    breakdowns: list[StatusBreakdown]


class AuditLogActor(BaseModel):
    id: uuid.UUID
    email: str
    display_name: Optional[str] = None
    role: UserRole

    model_config = ConfigDict(from_attributes=True)


class AuditLogEntryResponse(BaseModel):
    id: uuid.UUID
    action: str
    entity_type: Optional[str] = None
    entity_id: Optional[uuid.UUID] = None
    metadata: dict
    created_at: datetime
    actor: Optional[AuditLogActor] = None


class AuditLogListResponse(BaseModel):
    items: list[AuditLogEntryResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


class AuditActionsResponse(BaseModel):
    actions: list[str]

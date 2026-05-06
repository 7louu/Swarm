import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from swarm.database.models.user_schedule import ScheduleFrequency


class TriggerCreate(BaseModel):
    label: str = Field(min_length=1, max_length=255)
    action: str = Field(default="content_generation")
    payload_template: Optional[dict] = None


class TriggerUpdate(BaseModel):
    label: Optional[str] = Field(default=None, min_length=1, max_length=255)
    action: Optional[str] = None
    payload_template: Optional[dict] = None
    enabled: Optional[bool] = None


class TriggerResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    slug: str
    label: str
    action: str
    payload_template: Optional[dict] = None
    enabled: bool
    last_triggered_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TriggerListResponse(BaseModel):
    items: list[TriggerResponse]


class ScheduleCreate(BaseModel):
    label: str = Field(min_length=1, max_length=255)
    frequency: ScheduleFrequency
    hour: int = Field(ge=0, le=23)
    day_of_week: Optional[int] = Field(default=None, ge=0, le=6)
    action: str = Field(default="content_generation")
    payload: dict = Field(default_factory=dict)


class ScheduleUpdate(BaseModel):
    label: Optional[str] = Field(default=None, min_length=1, max_length=255)
    frequency: Optional[ScheduleFrequency] = None
    hour: Optional[int] = Field(default=None, ge=0, le=23)
    day_of_week: Optional[int] = Field(default=None, ge=0, le=6)
    action: Optional[str] = None
    payload: Optional[dict] = None
    enabled: Optional[bool] = None


class ScheduleResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    label: str
    frequency: ScheduleFrequency
    hour: int
    day_of_week: Optional[int] = None
    action: str
    payload: dict
    enabled: bool
    last_run_at: Optional[datetime] = None
    next_run_at: datetime
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ScheduleListResponse(BaseModel):
    items: list[ScheduleResponse]


class NotificationResponse(BaseModel):
    id: uuid.UUID
    type: str
    payload: dict
    read_at: Optional[datetime] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    page: int
    page_size: int
    has_more: bool


class WebhookFireResponse(BaseModel):
    status: str
    run_id: Optional[uuid.UUID] = None

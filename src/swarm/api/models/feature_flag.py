from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class FeatureFlagResponse(BaseModel):
    key: str
    enabled: bool
    description: Optional[str] = None
    updated_at: datetime


class FeatureFlagUpdateRequest(BaseModel):
    enabled: bool


class FeatureFlagListResponse(BaseModel):
    flags: list[FeatureFlagResponse]

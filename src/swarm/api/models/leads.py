from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from swarm.api.models.workspace_common import OwnerSummary, PaginatedResponse
from swarm.database.models.lead import LeadSource, LeadStatus


class LeadResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    email: Optional[str] = None
    company: Optional[str] = None
    linkedin_url: Optional[str] = None
    phone: Optional[str] = None
    source: LeadSource
    status: LeadStatus
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    owner: Optional[OwnerSummary] = None
    model_config = ConfigDict(from_attributes=True)


class LeadListResponse(PaginatedResponse[LeadResponse]):
    pass


class UpdateLeadRequest(BaseModel):
    status: Optional[LeadStatus] = None
    source: Optional[LeadSource] = None
    notes: Optional[str] = None

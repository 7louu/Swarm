from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from swarm.database.repositories.lead_repository import LeadSource, LeadStatus


class LeadResponse(BaseModel):
    id: str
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
    model_config = ConfigDict(from_attributes=True)


class LeadListResponse(BaseModel):
    items: list[LeadResponse]
    next_cursor: Optional[str] = None
    has_more: bool = False


class CreateLeadRequest(BaseModel):
    name: str
    email: Optional[str] = None
    company: Optional[str] = None
    linkedin_url: Optional[str] = None
    phone: Optional[str] = None
    source: LeadSource = LeadSource.OTH
    notes: Optional[str] = None


class UpdateLeadRequest(BaseModel):
    status: Optional[LeadStatus] = None
    notes_to_append: Optional[str] = None


class IntegrationRequiredResponse(BaseModel):
    error: str = "integration_required"
    provider: str = "hubspot"
    message: str

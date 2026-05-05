from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from swarm.integrations.registry import (
    IntegrationAuthType,
    IntegrationCategory,
    IntegrationStatus,
)


class IntegrationSite(BaseModel):
    cloud_id: str
    url: Optional[str] = None
    name: Optional[str] = None
    avatar_url: Optional[str] = None
    scopes: list[str] = []


class IntegrationConnection(BaseModel):
    connected: bool
    account_name: Optional[str] = None
    connected_at: Optional[datetime] = None
    sites: Optional[list[IntegrationSite]] = None


class IntegrationResponse(BaseModel):
    id: str
    name: str
    category: IntegrationCategory
    status: IntegrationStatus
    auth_type: IntegrationAuthType
    description: str
    logo_slug: str
    scopes: list[str]
    docs_url: Optional[str] = None
    connection: IntegrationConnection


class IntegrationListResponse(BaseModel):
    integrations: list[IntegrationResponse]


class IntegrationAuthUrlResponse(BaseModel):
    auth_url: str

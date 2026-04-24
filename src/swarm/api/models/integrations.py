from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from swarm.integrations.registry import (
    IntegrationAuthType,
    IntegrationCategory,
    IntegrationStatus,
)


class IntegrationConnection(BaseModel):
    """Per-user connection state for a live integration."""

    connected: bool
    account_name: Optional[str] = None
    connected_at: Optional[datetime] = None


class IntegrationResponse(BaseModel):
    """A single provider with static metadata + the current user's connection state."""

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

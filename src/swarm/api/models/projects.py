from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from swarm.api.models.workspace_common import OwnerSummary, PaginatedResponse
from swarm.database.models.project import ProjectStatus


class ProjectResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    description: Optional[str] = None
    status: ProjectStatus
    task_count: int = 0
    created_at: datetime
    updated_at: datetime
    owner: Optional[OwnerSummary] = None
    model_config = ConfigDict(from_attributes=True)


class ProjectListResponse(PaginatedResponse[ProjectResponse]):
    pass


class UpdateProjectRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[ProjectStatus] = None

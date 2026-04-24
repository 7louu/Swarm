from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from swarm.api.models.workspace_common import OwnerSummary, PaginatedResponse
from swarm.database.models.task import TaskPriority, TaskStatus


class TaskResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    project_id: uuid.UUID
    title: str
    description: Optional[str] = None
    status: TaskStatus
    priority: TaskPriority
    assigned_to: Optional[str] = None
    due_date: Optional[date] = None
    created_at: datetime
    updated_at: datetime
    owner: Optional[OwnerSummary] = None
    model_config = ConfigDict(from_attributes=True)


class TaskListResponse(PaginatedResponse[TaskResponse]):
    pass


class UpdateTaskRequest(BaseModel):
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    assigned_to: Optional[str] = None
    due_date: Optional[date] = None

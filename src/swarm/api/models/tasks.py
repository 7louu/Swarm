from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict

from swarm.database.repositories.task_repository import TaskPriority


class JiraAssigneeResponse(BaseModel):
    account_id: str
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class TaskResponse(BaseModel):
    id: str
    key: str
    project_key: str
    cloud_id: str
    title: str
    description: Optional[str] = None
    status_name: str
    status_category: str
    priority: TaskPriority
    assignee: Optional[JiraAssigneeResponse] = None
    due_date: Optional[date] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class TaskListResponse(BaseModel):
    items: list[TaskResponse]
    next_cursor: Optional[str] = None
    has_more: bool = False


class CreateTaskRequest(BaseModel):
    title: str
    description: Optional[str] = None
    priority: TaskPriority = TaskPriority.MEDIUM
    assignee_account_id: Optional[str] = None
    due_date: Optional[date] = None


class UpdateTaskRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[TaskPriority] = None
    assignee_account_id: Optional[str] = None
    due_date: Optional[date] = None
    status_name: Optional[str] = None
    notes_to_append: Optional[str] = None


class IntegrationRequiredResponse(BaseModel):
    error: str = "integration_required"
    provider: str = "atlassian"
    message: str

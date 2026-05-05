from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class JiraLeadResponse(BaseModel):
    account_id: str
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class ProjectResponse(BaseModel):
    id: str
    key: str
    name: str
    description: Optional[str] = None
    cloud_id: str
    lead: Optional[JiraLeadResponse] = None
    project_type_key: Optional[str] = None
    issue_count: Optional[int] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    next_cursor: Optional[str] = None
    has_more: bool = False


class CreateProjectRequest(BaseModel):
    key: str
    name: str
    lead_account_id: str
    description: Optional[str] = None
    project_type_key: str = "software"
    project_template_key: str = "com.pyxis.greenhopper.jira:gh-simplified-kanban-classic"


class UpdateProjectRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    lead_account_id: Optional[str] = None


class IntegrationRequiredResponse(BaseModel):
    error: str = "integration_required"
    provider: str = "atlassian"
    message: str

"""Project and task management tools for project management agents (Jira-backed)."""

from datetime import date
from typing import Optional, Type

from pydantic import BaseModel, ConfigDict, Field

from swarm.database.repositories.project_repository import (
    JiraProjectRepository,
    make_project_repository,
)
from swarm.database.repositories.task_repository import (
    JiraNotConnectedError,
    JiraTaskRepository,
    TaskPriority,
    make_task_repository,
)
from swarm.integrations.atlassian.client import JiraTransitionError
from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse

_NOT_CONNECTED_MESSAGE = (
    "Atlassian is not connected. Open Studio -> Integrations and connect Atlassian to manage projects and tasks."
)


async def _build_project_repo(tool: SwarmBaseTool) -> tuple[JiraProjectRepository, list[dict]]:
    return await make_project_repository(tool.user_id, tool.session, tool.atlassian_client)


async def _build_task_repo(tool: SwarmBaseTool) -> tuple[JiraTaskRepository, list[dict]]:
    return await make_task_repository(tool.user_id, tool.session, tool.atlassian_client)


def _resolve_cloud_id(sites: list[dict], cloud_id: Optional[str]) -> Optional[str]:
    if not sites:
        return None
    if cloud_id is None:
        return str(sites[0]["cloud_id"])
    for s in sites:
        if str(s.get("cloud_id")) == cloud_id:
            return cloud_id
    return None


class CreateProjectInput(BaseModel):
    key: str = Field(
        description="Jira project key (uppercase, 2-10 chars, e.g. 'SWARM').",
        min_length=2,
        max_length=10,
    )
    name: str = Field(description="Project name.", min_length=1, max_length=255)
    lead_account_id: Optional[str] = Field(
        default=None,
        description="Atlassian accountId of the project lead. Leave blank to default to the connected user.",
    )
    description: Optional[str] = Field(default=None, description="Project description.", max_length=2000)
    cloud_id: Optional[str] = Field(
        default=None,
        description="Atlassian cloud_id (site). Defaults to the user's first connected site.",
    )


class CreateProjectTool(SwarmBaseTool):
    name: str = "create_project"
    description: str = "Create a new Jira project. Assumes the connected user has manage:jira-project permission."
    args_schema: Type[BaseModel] = CreateProjectInput
    tags: list = ["jira_write", "project_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        key: str,
        name: str,
        lead_account_id: Optional[str] = None,
        description: Optional[str] = None,
        cloud_id: Optional[str] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo, sites = await _build_project_repo(self)
            resolved = _resolve_cloud_id(sites, cloud_id)
            if resolved is None:
                return self._build_error_response("No accessible Atlassian site for the requested cloud_id.")
            project = await repo.create(
                resolved,
                key=key,
                name=name,
                lead_account_id=lead_account_id,
                description=description,
            )
            return self._build_success_response(
                data={
                    "project_id": project.id,
                    "key": project.key,
                    "name": project.name,
                    "cloud_id": project.cloud_id,
                }
            )
        except JiraNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to create project: {e}")


class ListProjectsInput(BaseModel):
    query: Optional[str] = Field(default=None, description="Optional text to filter projects by name or key.")
    limit: int = Field(default=20, description="Maximum results to return.", ge=1, le=100)
    cloud_id: Optional[str] = Field(
        default=None,
        description="Atlassian cloud_id (site). Defaults to the user's first connected site.",
    )


class ListProjectsTool(SwarmBaseTool):
    name: str = "list_projects"
    description: str = "List Jira projects the connected user has access to."
    args_schema: Type[BaseModel] = ListProjectsInput
    tags: list = ["jira_read", "project_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        query: Optional[str] = None,
        limit: int = 20,
        cloud_id: Optional[str] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo, sites = await _build_project_repo(self)
            resolved = _resolve_cloud_id(sites, cloud_id)
            if resolved is None:
                return self._build_error_response("No accessible Atlassian site for the requested cloud_id.")

            projects, next_cursor = await repo.list(resolved, query=query, limit=limit)
            return self._build_success_response(
                data={
                    "projects": [
                        {
                            "key": p.key,
                            "name": p.name,
                            "lead": p.lead.display_name if p.lead else None,
                            "cloud_id": p.cloud_id,
                        }
                        for p in projects
                    ],
                    "total": len(projects),
                    "next_cursor": next_cursor,
                },
                has_more=next_cursor is not None,
            )
        except JiraNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to list projects: {e}")


class CreateTaskInput(BaseModel):
    project_key: str = Field(description="Jira project key (e.g. 'SWARM') the task belongs to.")
    title: str = Field(description="Task title (Jira issue summary).", min_length=1, max_length=255)
    description: str = Field(description="Task description.", min_length=1, max_length=2000)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM, description="Priority: low, medium, high, urgent.")
    assignee_account_id: Optional[str] = Field(
        default=None, description="Atlassian accountId of the assignee.", max_length=255
    )
    due_date: Optional[date] = Field(default=None, description="Task due date (YYYY-MM-DD format).")
    cloud_id: Optional[str] = Field(default=None, description="Atlassian cloud_id (site).")


class CreateTaskTool(SwarmBaseTool):
    name: str = "create_task"
    description: str = "Create a new task (Jira issue of type Task) in a project."
    args_schema: Type[BaseModel] = CreateTaskInput
    tags: list = ["jira_write", "project_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        project_key: str,
        title: str,
        description: str,
        priority: TaskPriority = TaskPriority.MEDIUM,
        assignee_account_id: Optional[str] = None,
        due_date: Optional[date] = None,
        cloud_id: Optional[str] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo, sites = await _build_task_repo(self)
            resolved = _resolve_cloud_id(sites, cloud_id)
            if resolved is None:
                return self._build_error_response("No accessible Atlassian site for the requested cloud_id.")
            task = await repo.create(
                resolved,
                project_key=project_key,
                title=title,
                description=description,
                priority=priority,
                assignee_account_id=assignee_account_id,
                due_date=due_date,
            )
            return self._build_success_response(
                data={
                    "task_id": task.id,
                    "task_key": task.key,
                    "project_key": task.project_key,
                    "title": task.title,
                    "status_name": task.status_name,
                    "priority": task.priority.value,
                    "cloud_id": task.cloud_id,
                }
            )
        except JiraNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to create task: {e}")


class UpdateTaskInput(BaseModel):
    task_key: str = Field(description="Jira issue key (e.g. 'SWARM-12') or issue id.")
    status_name: Optional[str] = Field(
        default=None,
        description="Target Jira status name to transition to (e.g. 'In Progress', 'Done').",
    )
    priority: Optional[TaskPriority] = Field(default=None, description="New priority: low, medium, high, urgent.")
    assignee_account_id: Optional[str] = Field(default=None, description="New assignee Atlassian accountId.")
    notes: Optional[str] = Field(
        default=None, description="Additional notes to append to description.", max_length=2000
    )
    cloud_id: Optional[str] = Field(default=None, description="Atlassian cloud_id (site).")


class UpdateTaskTool(SwarmBaseTool):
    name: str = "update_task"
    description: str = "Update a Jira task: transition status, change priority/assignee, or append notes."
    args_schema: Type[BaseModel] = UpdateTaskInput
    tags: list = ["jira_write", "project_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        task_key: str,
        status_name: Optional[str] = None,
        priority: Optional[TaskPriority] = None,
        assignee_account_id: Optional[str] = None,
        notes: Optional[str] = None,
        cloud_id: Optional[str] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo, sites = await _build_task_repo(self)
            resolved = _resolve_cloud_id(sites, cloud_id)
            if resolved is None:
                return self._build_error_response("No accessible Atlassian site for the requested cloud_id.")

            if status_name is not None:
                try:
                    await repo.transition(resolved, task_key, target_status_name=status_name)
                except JiraTransitionError as exc:
                    return self._build_error_response(
                        f"Invalid transition: {exc}. Available: {', '.join(exc.available) or 'none'}"
                    )

            has_field_updates = any(v is not None for v in (priority, assignee_account_id, notes))
            if has_field_updates:
                task = await repo.update(
                    resolved,
                    task_key,
                    priority=priority,
                    assignee_account_id=assignee_account_id,
                    append_note=notes,
                )
            else:
                task = await repo.get(resolved, task_key)

            if task is None:
                return self._build_error_response(f"Task not found: {task_key}")

            return self._build_success_response(
                data={
                    "task_id": task.id,
                    "task_key": task.key,
                    "title": task.title,
                    "status_name": task.status_name,
                    "priority": task.priority.value,
                }
            )
        except JiraNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to update task: {e}")


class ListTasksInput(BaseModel):
    project_key: str = Field(description="Jira project key (e.g. 'SWARM') to list tasks from.")
    status: Optional[str] = Field(default=None, description="Filter by Jira status name (e.g. 'To Do', 'Done').")
    limit: int = Field(default=20, description="Maximum results to return.", ge=1, le=100)
    cloud_id: Optional[str] = Field(default=None, description="Atlassian cloud_id (site).")


class ListTasksTool(SwarmBaseTool):
    name: str = "list_tasks"
    description: str = "List tasks (Jira issues of type Task) in a project, optionally filtered by status."
    args_schema: Type[BaseModel] = ListTasksInput
    tags: list = ["jira_read", "project_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        project_key: str,
        status: Optional[str] = None,
        limit: int = 20,
        cloud_id: Optional[str] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo, sites = await _build_task_repo(self)
            resolved = _resolve_cloud_id(sites, cloud_id)
            if resolved is None:
                return self._build_error_response("No accessible Atlassian site for the requested cloud_id.")

            tasks, next_token = await repo.list_for_project(
                resolved,
                project_key,
                status=status,
                limit=limit,
            )

            return self._build_success_response(
                data={
                    "tasks": [
                        {
                            "task_id": t.id,
                            "task_key": t.key,
                            "project_key": t.project_key,
                            "title": t.title,
                            "status_name": t.status_name,
                            "status_category": t.status_category,
                            "priority": t.priority.value,
                            "assignee_account_id": t.assignee.account_id if t.assignee else None,
                        }
                        for t in tasks
                    ],
                    "total": len(tasks),
                },
                has_more=next_token is not None,
            )
        except JiraNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to list tasks: {e}")

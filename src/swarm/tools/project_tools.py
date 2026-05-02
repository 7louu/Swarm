"""Project and task management tools for project management agents."""

from datetime import date
from typing import Optional, Type
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from swarm.database.models.project import Project, ProjectStatus
from swarm.database.models.task import Task, TaskPriority, TaskStatus
from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse


class CreateProjectInput(BaseModel):
    name: str = Field(description="Project name.", min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, description="Project description.", max_length=2000)


class CreateProjectTool(SwarmBaseTool):
    name: str = "create_project"
    description: str = "Create a new project. Status is auto-assigned to 'active'."
    args_schema: Type[BaseModel] = CreateProjectInput
    tags: list = ["database_write", "project_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(self, name: str, description: Optional[str] = None) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            project = Project(
                owner_id=self.user_id,
                name=name,
                description=description,
                status=ProjectStatus.ACTIVE,
            )
            self.session.add(project)
            await self.session.commit()
            await self.session.refresh(project)

            return self._build_success_response(
                data={
                    "project_id": str(project.id),
                    "name": project.name,
                    "status": project.status.value,
                }
            )
        except IntegrityError as e:
            await self.session.rollback()
            return self._build_error_response(f"Constraint violation creating project: {str(e.orig)}")
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to create project: {str(e)}")


class CreateTaskInput(BaseModel):
    project_id: UUID = Field(description="The project ID this task belongs to.")
    title: str = Field(description="Task title.", min_length=1, max_length=255)
    description: str = Field(description="Task description.", min_length=1, max_length=2000)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM, description="Priority: low, medium, high, urgent.")
    assigned_to: Optional[str] = Field(default=None, description="Assign task to user.", max_length=255)
    due_date: Optional[date] = Field(default=None, description="Task due date (YYYY-MM-DD format).")


class CreateTaskTool(SwarmBaseTool):
    name: str = "create_task"
    description: str = "Create a new task in a project. Validates project exists. Status auto-assigned to 'todo'."
    args_schema: Type[BaseModel] = CreateTaskInput
    tags: list = ["database_write", "project_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        project_id: UUID,
        title: str,
        description: str,
        priority: TaskPriority = TaskPriority.MEDIUM,
        assigned_to: Optional[str] = None,
        due_date: Optional[date] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            # Validate project exists and is owned by the current user
            project_stmt = select(Project).where(Project.id == project_id, Project.owner_id == self.user_id)
            project_result = await self.session.execute(project_stmt)
            project = project_result.scalars().first()

            if project is None:
                return self._build_error_response(f"Project not found: {project_id}")

            task = Task(
                owner_id=self.user_id,
                project_id=project_id,
                title=title,
                description=description,
                priority=priority,
                assigned_to=assigned_to,
                due_date=due_date,
                status=TaskStatus.TODO,
            )
            self.session.add(task)
            await self.session.commit()
            await self.session.refresh(task)

            return self._build_success_response(
                data={
                    "task_id": str(task.id),
                    "project_id": str(task.project_id),
                    "title": task.title,
                    "status": task.status.value,
                    "priority": task.priority.value,
                }
            )
        except IntegrityError as e:
            await self.session.rollback()
            return self._build_error_response(f"Constraint violation creating task: {str(e.orig)}")
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to create task: {str(e)}")


class UpdateTaskInput(BaseModel):
    task_id: UUID = Field(description="The task ID to update.")
    status: Optional[TaskStatus] = Field(default=None, description="New status: todo, in_progress, done, blocked.")
    notes: Optional[str] = Field(default=None, description="Additional notes to append.", max_length=2000)


class UpdateTaskTool(SwarmBaseTool):
    name: str = "update_task"
    description: str = "Update an existing task status and/or add notes."
    args_schema: Type[BaseModel] = UpdateTaskInput
    tags: list = ["database_write", "project_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self, task_id: UUID, status: Optional[TaskStatus] = None, notes: Optional[str] = None
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            stmt = select(Task).where(Task.id == task_id, Task.owner_id == self.user_id)
            result = await self.session.execute(stmt)
            task = result.scalars().first()

            if task is None:
                return self._build_error_response(f"Task not found: {task_id}")

            if status is not None:
                task.status = status

            if notes is not None:
                task.description = (task.description or "") + f"\n[NOTE] {notes}"

            await self.session.commit()
            await self.session.refresh(task)

            return self._build_success_response(
                data={
                    "task_id": str(task.id),
                    "title": task.title,
                    "status": task.status.value,
                    "priority": task.priority.value,
                }
            )
        except IntegrityError as e:
            await self.session.rollback()
            return self._build_error_response(f"Constraint violation updating task: {str(e.orig)}")
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to update task: {str(e)}")


class ListTasksInput(BaseModel):
    project_id: Optional[UUID] = Field(default=None, description="Filter by project ID.")
    status: Optional[TaskStatus] = Field(
        default=None, description="Filter by status: todo, in_progress, done, blocked."
    )
    limit: int = Field(default=20, description="Maximum results to return.", ge=1, le=100)


class ListTasksTool(SwarmBaseTool):
    name: str = "list_tasks"
    description: str = "List tasks with optional filters by project and status."
    args_schema: Type[BaseModel] = ListTasksInput
    tags: list = ["database_read", "project_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self, project_id: Optional[UUID] = None, status: Optional[TaskStatus] = None, limit: int = 20
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            stmt = select(Task).where(Task.owner_id == self.user_id)

            if project_id is not None:
                stmt = stmt.where(Task.project_id == project_id)

            if status is not None:
                stmt = stmt.where(Task.status == status)

            stmt = stmt.limit(limit + 1)

            result = await self.session.execute(stmt)
            tasks = list(result.scalars().all())
            has_more = len(tasks) > limit
            if has_more:
                tasks = tasks[:limit]

            return self._build_success_response(
                data={
                    "tasks": [
                        {
                            "task_id": str(t.id),
                            "project_id": str(t.project_id),
                            "title": t.title,
                            "status": t.status.value,
                            "priority": t.priority.value,
                            "assigned_to": t.assigned_to,
                        }
                        for t in tasks
                    ],
                    "total": len(tasks),
                },
                has_more=has_more,
            )
        except Exception as e:
            return self._build_error_response(f"Failed to list tasks: {str(e)}")

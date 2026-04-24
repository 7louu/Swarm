from __future__ import annotations

import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.projects import (
    ProjectListResponse,
    ProjectResponse,
    UpdateProjectRequest,
)
from swarm.api.models.tasks import TaskListResponse, TaskResponse
from swarm.api.services.workspace import (
    DEFAULT_PAGE_SIZE,
    apply_sort,
    apply_text_search,
    build_owner_map,
    clamp_pagination,
    count_total,
    paginate,
)
from swarm.database.models.project import Project, ProjectStatus
from swarm.database.models.task import Task, TaskPriority, TaskStatus
from swarm.database.models.user import User, UserRole
from swarm.database.scoping import scope_to_owner
from swarm.database.session import get_session

router = APIRouter()

_PROJECT_SORT_FIELDS = {"created_at", "updated_at", "name", "status"}
_TASK_SORT_FIELDS = {"created_at", "updated_at", "priority", "status", "due_date"}


async def _task_counts(session: AsyncSession, project_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not project_ids:
        return {}
    stmt = (
        select(Task.project_id, func.count(Task.id)).where(Task.project_id.in_(project_ids)).group_by(Task.project_id)
    )
    rows = await session.execute(stmt)
    return {pid: int(count) for pid, count in rows.all()}


def _to_project_response(
    project: Project,
    owner_map: dict[uuid.UUID, object],
    task_counts: dict[uuid.UUID, int],
) -> ProjectResponse:
    response = ProjectResponse.model_validate(project)
    response.task_count = task_counts.get(project.id, 0)
    owner = owner_map.get(project.owner_id)
    if owner is not None:
        response.owner = owner  # type: ignore[assignment]
    return response


def _to_task_response(task: Task, owner_map: dict[uuid.UUID, object]) -> TaskResponse:
    response = TaskResponse.model_validate(task)
    owner = owner_map.get(task.owner_id)
    if owner is not None:
        response.owner = owner  # type: ignore[assignment]
    return response


@router.get("/projects", response_model=ProjectListResponse)
async def list_projects(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    status: Optional[ProjectStatus] = None,
    q: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1),
    sort: str = "created_at",
    order: str = "desc",
) -> ProjectListResponse:
    page, page_size = clamp_pagination(page, page_size)
    stmt = select(Project)
    stmt = scope_to_owner(stmt, Project, current_user)
    if status is not None:
        stmt = stmt.where(Project.status == status)
    stmt = apply_text_search(stmt, q, [Project.name, Project.description])

    total = await count_total(session, stmt, Project)
    stmt = apply_sort(stmt, Project, sort, order, _PROJECT_SORT_FIELDS)
    stmt = paginate(stmt, page, page_size)

    result = await session.execute(stmt)
    projects = list(result.scalars().all())
    owner_map = await build_owner_map(session, [p.owner_id for p in projects], current_user)
    counts = await _task_counts(session, [p.id for p in projects])
    items = [_to_project_response(p, owner_map, counts) for p in projects]
    return ProjectListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )


@router.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    result = await session.execute(select(Project).where(Project.id == project_id))
    project = result.scalars().first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if current_user.role == UserRole.USER and project.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")
    owner_map = await build_owner_map(session, [project.owner_id], current_user)
    counts = await _task_counts(session, [project.id])
    return _to_project_response(project, owner_map, counts)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: uuid.UUID,
    update: UpdateProjectRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ProjectResponse:
    result = await session.execute(select(Project).where(Project.id == project_id))
    project = result.scalars().first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

    is_admin = current_user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN)
    is_owner = project.owner_id == current_user.id
    if not is_admin and not is_owner:
        raise HTTPException(status_code=404, detail="Project not found")

    for key, value in update.model_dump(exclude_unset=True).items():
        setattr(project, key, value)

    await session.commit()
    await session.refresh(project)
    logging.info("project %s updated by user %s", project_id, current_user.id)
    owner_map = await build_owner_map(session, [project.owner_id], current_user)
    counts = await _task_counts(session, [project.id])
    return _to_project_response(project, owner_map, counts)


@router.get("/projects/{project_id}/tasks", response_model=TaskListResponse)
async def list_project_tasks(
    project_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    status: Optional[TaskStatus] = None,
    priority: Optional[TaskPriority] = None,
    assigned_to: Optional[str] = None,
    q: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1),
    sort: str = "created_at",
    order: str = "desc",
) -> TaskListResponse:
    # Verify the project is visible to the caller (404 leaks nothing).
    project_row = await session.execute(select(Project).where(Project.id == project_id))
    project = project_row.scalars().first()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if current_user.role == UserRole.USER and project.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found")

    page, page_size = clamp_pagination(page, page_size)
    stmt = select(Task).where(Task.project_id == project_id)
    # Scope by task owner; admins see all, regular users only their own tasks
    # even within a project they can view.
    stmt = scope_to_owner(stmt, Task, current_user)
    if status is not None:
        stmt = stmt.where(Task.status == status)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority)
    if assigned_to:
        stmt = stmt.where(Task.assigned_to == assigned_to)
    stmt = apply_text_search(stmt, q, [Task.title, Task.description])

    total = await count_total(session, stmt, Task)
    stmt = apply_sort(stmt, Task, sort, order, _TASK_SORT_FIELDS)
    stmt = paginate(stmt, page, page_size)

    result = await session.execute(stmt)
    tasks = list(result.scalars().all())
    owner_map = await build_owner_map(session, [t.owner_id for t in tasks], current_user)
    items = [_to_task_response(t, owner_map) for t in tasks]
    return TaskListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.projects import (
    CreateProjectRequest,
    IntegrationRequiredResponse,
    ProjectListResponse,
    ProjectResponse,
    UpdateProjectRequest,
)
from swarm.api.models.tasks import TaskListResponse, TaskResponse
from swarm.database.models.user import User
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
from swarm.database.session import get_session
from swarm.integrations.atlassian.client import AtlassianAuthError

router = APIRouter()


def _integration_required_error() -> HTTPException:
    payload = IntegrationRequiredResponse(
        message="Connect your Atlassian account to manage projects and tasks.",
    )
    return HTTPException(status_code=409, detail=payload.model_dump())


def _atlassian_unavailable() -> HTTPException:
    return HTTPException(status_code=503, detail="Atlassian integration not configured")


@asynccontextmanager
async def _atlassian_api():
    try:
        yield
    except AtlassianAuthError:
        raise _integration_required_error()


async def _get_project_repo(
    request: Request, current_user: User, session: AsyncSession
) -> tuple[JiraProjectRepository, list[dict]]:
    client = getattr(request.app.state, "atlassian_client", None)
    if client is None:
        raise _atlassian_unavailable()
    try:
        return await make_project_repository(current_user.id, session, client)
    except (JiraNotConnectedError, AtlassianAuthError):
        raise _integration_required_error()


async def _get_task_repo(
    request: Request, current_user: User, session: AsyncSession
) -> tuple[JiraTaskRepository, list[dict]]:
    client = getattr(request.app.state, "atlassian_client", None)
    if client is None:
        raise _atlassian_unavailable()
    try:
        return await make_task_repository(current_user.id, session, client)
    except (JiraNotConnectedError, AtlassianAuthError):
        raise _integration_required_error()


def _resolve_cloud_id(sites: list[dict], cloud_id: Optional[str]) -> str:
    if not sites:
        raise _integration_required_error()
    if cloud_id is None:
        return str(sites[0]["cloud_id"])
    for s in sites:
        if str(s.get("cloud_id")) == cloud_id:
            return cloud_id
    raise HTTPException(status_code=404, detail="Atlassian site not accessible")


@router.get("/projects", response_model=ProjectListResponse)
async def list_projects(
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    cloud_id: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    after: Optional[str] = None,
) -> ProjectListResponse:
    repo, sites = await _get_project_repo(request, current_user, session)
    resolved = _resolve_cloud_id(sites, cloud_id)
    async with _atlassian_api():
        projects, next_cursor = await repo.list(resolved, query=q, after=after, limit=limit)
    items = [ProjectResponse.model_validate(p) for p in projects]
    return ProjectListResponse(
        items=items,
        next_cursor=next_cursor,
        has_more=next_cursor is not None,
    )


@router.get("/projects/{project_id_or_key}", response_model=ProjectResponse)
async def get_project(
    project_id_or_key: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    cloud_id: Optional[str] = None,
) -> ProjectResponse:
    repo, sites = await _get_project_repo(request, current_user, session)
    resolved = _resolve_cloud_id(sites, cloud_id)
    async with _atlassian_api():
        project = await repo.get(resolved, project_id_or_key)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return ProjectResponse.model_validate(project)


@router.post("/projects", response_model=ProjectResponse, status_code=201)
async def create_project(
    payload: CreateProjectRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    cloud_id: Optional[str] = None,
) -> ProjectResponse:
    repo, sites = await _get_project_repo(request, current_user, session)
    resolved = _resolve_cloud_id(sites, cloud_id)
    async with _atlassian_api():
        project = await repo.create(
            resolved,
            key=payload.key,
            name=payload.name,
            lead_account_id=payload.lead_account_id,
            description=payload.description,
            project_type_key=payload.project_type_key,
            project_template_key=payload.project_template_key,
        )
    logging.info("project %s created by user %s", project.key, current_user.id)
    return ProjectResponse.model_validate(project)


@router.patch("/projects/{project_id_or_key}", response_model=ProjectResponse)
async def update_project(
    project_id_or_key: str,
    update: UpdateProjectRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    cloud_id: Optional[str] = None,
) -> ProjectResponse:
    repo, sites = await _get_project_repo(request, current_user, session)
    resolved = _resolve_cloud_id(sites, cloud_id)
    async with _atlassian_api():
        project = await repo.update(
            resolved,
            project_id_or_key,
            name=update.name,
            description=update.description,
            lead_account_id=update.lead_account_id,
        )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    logging.info("project %s updated by user %s", project_id_or_key, current_user.id)
    return ProjectResponse.model_validate(project)


@router.get("/projects/{project_key}/tasks", response_model=TaskListResponse)
async def list_project_tasks(
    project_key: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    cloud_id: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[TaskPriority] = None,
    assignee_account_id: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    after: Optional[str] = None,
) -> TaskListResponse:
    repo, sites = await _get_task_repo(request, current_user, session)
    resolved = _resolve_cloud_id(sites, cloud_id)
    async with _atlassian_api():
        tasks, next_cursor = await repo.list_for_project(
            resolved,
            project_key,
            status=status,
            priority=priority,
            assignee_account_id=assignee_account_id,
            text_query=q,
            next_page_token=after,
            limit=limit,
        )
    items = [TaskResponse.model_validate(t) for t in tasks]
    return TaskListResponse(
        items=items,
        next_cursor=next_cursor,
        has_more=next_cursor is not None,
    )

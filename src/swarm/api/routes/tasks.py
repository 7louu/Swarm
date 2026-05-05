import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.tasks import (
    CreateTaskRequest,
    IntegrationRequiredResponse,
    TaskResponse,
    UpdateTaskRequest,
)
from swarm.database.models.user import User
from swarm.database.repositories.task_repository import (
    JiraNotConnectedError,
    JiraTaskRepository,
    make_task_repository,
)
from swarm.database.session import get_session
from swarm.integrations.atlassian.client import JiraTransitionError

router = APIRouter()


def _integration_required_error() -> HTTPException:
    payload = IntegrationRequiredResponse(
        message="Connect your Atlassian account to manage tasks.",
    )
    return HTTPException(status_code=409, detail=payload.model_dump())


def _atlassian_unavailable() -> HTTPException:
    return HTTPException(status_code=503, detail="Atlassian integration not configured")


async def _get_repo(
    request: Request, current_user: User, session: AsyncSession
) -> tuple[JiraTaskRepository, list[dict]]:
    client = getattr(request.app.state, "atlassian_client", None)
    if client is None:
        raise _atlassian_unavailable()
    try:
        return await make_task_repository(current_user.id, session, client)
    except JiraNotConnectedError:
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


@router.get("/tasks/{task_id_or_key}", response_model=TaskResponse)
async def get_task(
    task_id_or_key: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    cloud_id: Optional[str] = None,
) -> TaskResponse:
    repo, sites = await _get_repo(request, current_user, session)
    resolved = _resolve_cloud_id(sites, cloud_id)
    task = await repo.get(resolved, task_id_or_key)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskResponse.model_validate(task)


@router.post("/projects/{project_key}/tasks", response_model=TaskResponse, status_code=201)
async def create_task(
    project_key: str,
    payload: CreateTaskRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    cloud_id: Optional[str] = None,
) -> TaskResponse:
    repo, sites = await _get_repo(request, current_user, session)
    resolved = _resolve_cloud_id(sites, cloud_id)
    task = await repo.create(
        resolved,
        project_key=project_key,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        assignee_account_id=payload.assignee_account_id,
        due_date=payload.due_date,
    )
    logging.info("task %s created by user %s", task.key, current_user.id)
    return TaskResponse.model_validate(task)


@router.patch("/tasks/{task_id_or_key}", response_model=TaskResponse)
async def update_task(
    task_id_or_key: str,
    update: UpdateTaskRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    cloud_id: Optional[str] = None,
) -> TaskResponse:
    repo, sites = await _get_repo(request, current_user, session)
    resolved = _resolve_cloud_id(sites, cloud_id)

    if update.status_name is not None:
        try:
            await repo.transition(resolved, task_id_or_key, target_status_name=update.status_name)
        except JiraTransitionError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "invalid_transition",
                    "message": str(exc),
                    "available": exc.available,
                },
            )

    has_field_updates = any(
        v is not None
        for v in (
            update.title,
            update.description,
            update.priority,
            update.assignee_account_id,
            update.due_date,
            update.notes_to_append,
        )
    )
    if has_field_updates:
        task = await repo.update(
            resolved,
            task_id_or_key,
            title=update.title,
            description=update.description,
            priority=update.priority,
            assignee_account_id=update.assignee_account_id,
            due_date=update.due_date,
            append_note=update.notes_to_append,
        )
    else:
        task = await repo.get(resolved, task_id_or_key)

    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    logging.info("task %s updated by user %s", task_id_or_key, current_user.id)
    return TaskResponse.model_validate(task)

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.tasks import TaskResponse, UpdateTaskRequest
from swarm.api.services.workspace import build_owner_map
from swarm.database.models.task import Task
from swarm.database.models.user import User, UserRole
from swarm.database.session import get_session

router = APIRouter()


def _to_response(task: Task, owner_map: dict[uuid.UUID, object]) -> TaskResponse:
    response = TaskResponse.model_validate(task)
    owner = owner_map.get(task.owner_id)
    if owner is not None:
        response.owner = owner  # type: ignore[assignment]
    return response


@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TaskResponse:
    result = await session.execute(select(Task).where(Task.id == task_id))
    task = result.scalars().first()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if current_user.role == UserRole.USER and task.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Task not found")
    owner_map = await build_owner_map(session, [task.owner_id], current_user)
    return _to_response(task, owner_map)


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: uuid.UUID,
    update: UpdateTaskRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TaskResponse:
    result = await session.execute(select(Task).where(Task.id == task_id))
    task = result.scalars().first()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    is_admin = current_user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN)
    is_owner = task.owner_id == current_user.id
    if not is_admin and not is_owner:
        raise HTTPException(status_code=404, detail="Task not found")

    if update.assigned_to is not None and not is_admin:
        raise HTTPException(status_code=403, detail="Only admins can reassign tasks")

    for key, value in update.model_dump(exclude_unset=True).items():
        setattr(task, key, value)

    await session.commit()
    await session.refresh(task)
    logging.info("task %s updated by user %s", task_id, current_user.id)
    owner_map = await build_owner_map(session, [task.owner_id], current_user)
    return _to_response(task, owner_map)

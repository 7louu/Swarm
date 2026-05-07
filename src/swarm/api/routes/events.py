import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user, require_admin
from swarm.api.models.events import CreateEvent, EventListResponse, EventResponse, UpdateEvent
from swarm.api.services.workspace import (
    DEFAULT_PAGE_SIZE,
    build_owner_map,
    clamp_pagination,
    count_total,
    paginate,
)
from swarm.database.models.company_event import CompanyEvent, EventPriority, EventStatus
from swarm.database.models.user import User, UserRole
from swarm.database.scoping import scope_to_owner
from swarm.database.session import get_session

router = APIRouter()


def _to_response(event: CompanyEvent, owner_map: dict[uuid.UUID, object]) -> EventResponse:
    response = EventResponse.model_validate(event)
    owner = owner_map.get(event.owner_id)
    if owner is not None:
        response.owner = owner  # type: ignore[assignment]
    return response


@router.post("/events", status_code=201)
async def create_event(
    event: CreateEvent,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> EventResponse:
    statement = await session.execute(
        select(CompanyEvent).where((CompanyEvent.title == event.title) & (CompanyEvent.type == event.type))
    )
    duplicate_event = statement.scalars().first()
    if duplicate_event:
        logging.warning(f"Duplicate event detected: {event.title} of type {event.type}")
        raise HTTPException(
            status_code=409,
            detail="An event with the same title and type already exists",
        )

    db_event = CompanyEvent(
        owner_id=current_user.id,
        type=event.type,
        title=event.title,
        description=event.description,
        source_url=event.source_url,
        priority=event.priority,
    )
    session.add(db_event)
    await session.commit()
    await session.refresh(db_event)

    return EventResponse.model_validate(db_event)


@router.get("/events", response_model=EventListResponse)
async def get_events(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    status: Optional[EventStatus] = None,
    priority: Optional[EventPriority] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1),
) -> EventListResponse:
    page, page_size = clamp_pagination(page, page_size)
    stmt = select(CompanyEvent).where(CompanyEvent.status != EventStatus.DELETED)
    stmt = scope_to_owner(stmt, CompanyEvent, current_user)
    if status:
        stmt = stmt.where(CompanyEvent.status == status)
    if priority:
        stmt = stmt.where(CompanyEvent.priority == priority)

    total = await count_total(session, stmt, CompanyEvent)
    stmt = stmt.order_by(CompanyEvent.created_at.desc())
    stmt = paginate(stmt, page, page_size)
    result = await session.execute(stmt)
    events = list(result.scalars().all())
    owner_map = await build_owner_map(session, [e.owner_id for e in events], current_user)
    items = [_to_response(e, owner_map) for e in events]
    return EventListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )


@router.get("/events/{event_id}", response_model=EventResponse)
async def get_event_by_id(
    event_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> EventResponse:
    statement = await session.execute(
        select(CompanyEvent).where(CompanyEvent.id == event_id).where(CompanyEvent.status != EventStatus.DELETED)
    )
    event = statement.scalars().first()
    if not event:
        raise HTTPException(status_code=404, detail="Event with the specified ID not found")
    if current_user.role == UserRole.USER and event.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Event with the specified ID not found")
    owner_map = await build_owner_map(session, [event.owner_id], current_user)
    return _to_response(event, owner_map)


@router.patch("/events/{event_id}")
async def update_event(
    event_id: uuid.UUID,
    event_update: UpdateEvent,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> EventResponse:
    statement = await session.execute(
        select(CompanyEvent).where(CompanyEvent.id == event_id).where(CompanyEvent.status != EventStatus.DELETED)
    )
    db_event = statement.scalars().first()
    if not db_event:
        raise HTTPException(status_code=404, detail="Event with the specified ID not found")
    if current_user.role == UserRole.USER and db_event.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Event with the specified ID not found")

    update_data = event_update.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(db_event, key, value)

    await session.commit()
    await session.refresh(db_event)

    return EventResponse.model_validate(db_event)


@router.delete("/events/{event_id}", status_code=204)
async def delete_event(
    event_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> None:
    statement = await session.execute(
        select(CompanyEvent).where(CompanyEvent.id == event_id).where(CompanyEvent.status != EventStatus.DELETED)
    )
    db_event = statement.scalars().first()
    if not db_event:
        raise HTTPException(status_code=404, detail="Event with the specified ID not found")

    await session.execute(
        update(CompanyEvent)
        .where(CompanyEvent.id == event_id)
        .values(
            status=EventStatus.DELETED,
            deleted_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
    )
    await session.commit()

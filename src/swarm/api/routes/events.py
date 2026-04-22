import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user, require_admin
from swarm.api.models.events import CreateEvent, EventResponse, UpdateEvent
from swarm.database.models.company_event import CompanyEvent, EventPriority, EventStatus
from swarm.database.models.user import User
from swarm.database.session import get_session

router = APIRouter()


@router.post("/events", status_code=201)
async def create_event(
    event: CreateEvent,
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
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
        owner_id=_current_user.id,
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


@router.get("/events")
async def get_events(
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(get_current_user),
    status: Optional[EventStatus] = None,
    priority: Optional[EventPriority] = None,
    page_size: int = 10,
    current_page: int = 1,
) -> list[EventResponse]:
    offset_value = (current_page - 1) * page_size
    query = select(CompanyEvent).where(CompanyEvent.status != EventStatus.DELETED)
    if status:
        query = query.where(CompanyEvent.status == status)
    if priority:
        query = query.where(CompanyEvent.priority == priority)

    query = query.order_by(CompanyEvent.created_at).offset(offset_value).limit(page_size)
    statement = await session.execute(query)
    events = statement.scalars().all()

    return [EventResponse.model_validate(event) for event in events]


@router.get("/events/{event_id}")
async def get_event_by_id(
    event_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(get_current_user),
) -> EventResponse:
    statement = await session.execute(
        select(CompanyEvent).where(CompanyEvent.id == event_id).where(CompanyEvent.status != EventStatus.DELETED)
    )
    event = statement.scalars().first()
    if not event:
        raise HTTPException(status_code=404, detail="Event with the specified ID not found")

    return EventResponse.model_validate(event)


@router.patch("/events/{event_id}")
async def update_event(
    event_id: uuid.UUID,
    event_update: UpdateEvent,
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> EventResponse:
    statement = await session.execute(
        select(CompanyEvent).where(CompanyEvent.id == event_id).where(CompanyEvent.status != EventStatus.DELETED)
    )
    db_event = statement.scalars().first()
    if not db_event:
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

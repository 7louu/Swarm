from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from swarm.api.models.events import CreateEvent, EventResponse, UpdateEvent
from swarm.api.services.dependencies import get_session
from swarm.database.models.company_event import CompanyEvent, EventPriority, EventStatus
from sqlalchemy import select, update
from typing import Optional
import uuid
import logging


router = APIRouter()

@router.post("/events", status_code=201)
async def create_event(event: CreateEvent, session: AsyncSession = Depends(get_session)) -> EventResponse:
    statement = await session.execute(select(CompanyEvent).where((CompanyEvent.title == event.title) & (CompanyEvent.type == event.type)))
    duplicate_event = statement.scalars().first()
    if duplicate_event:
        logging.warning(f"Duplicate event detected: {event.title} of type {event.type}")
        raise HTTPException(status_code=409, detail="An event with the same title and type already exists")

    db_event = CompanyEvent(
        type=event.type,
        title=event.title,
        description=event.description,
        source_url=event.source_url,
        priority=event.priority
    )
    session.add(db_event)
    await session.commit()
    await session.refresh(db_event)

    return EventResponse(
        id=db_event.id,
        type=db_event.type,
        title=db_event.title,
        description=db_event.description,
        source_url=db_event.source_url,
        priority=db_event.priority,
        status=db_event.status,
        created_at=db_event.created_at,
        updated_at=db_event.updated_at
    )

@router.get("/events")
async def get_events(
    session: AsyncSession = Depends(get_session),
    status: Optional[EventStatus] = None,
    priority: Optional[EventPriority] = None,
    page_size = 10,
    current_page = 1
) -> list[EventResponse]:
    offset_value = (current_page - 1) * page_size
    if status and priority:
        statement = await session.execute(select(CompanyEvent).where((CompanyEvent.status == status) & (CompanyEvent.priority == priority)).order_by(CompanyEvent.created_at).offset(offset_value).limit(page_size))
    else:
        statement = await session.execute(select(CompanyEvent).order_by(CompanyEvent.created_at).offset(offset_value).limit(page_size))
    events = statement.scalars().all()

    return [EventResponse(
        id=event.id,
        type=event.type,
        title=event.title,
        description=event.description,
        source_url=event.source_url,
        priority=event.priority,
        status=event.status,
        created_at=event.created_at,
        updated_at=event.updated_at
    ) for event in events]

@router.get("/events/{event_id}")
async def get_event_by_id(event_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> EventResponse:
    statement = await session.execute(select(CompanyEvent).where(CompanyEvent.id == event_id))
    event = statement.scalars().first()
    if not event:
        raise HTTPException(status_code=404, detail="Event with the specified ID not found")

    return EventResponse(
        id=event.id,
        type=event.type,
        title=event.title,
        description=event.description,
        source_url=event.source_url,
        priority=event.priority,
        status=event.status,
        created_at=event.created_at,
        updated_at=event.updated_at
    )

@router.patch("/events/{event_id}")
async def update_event(event_id: uuid.UUID, event: UpdateEvent, session: AsyncSession = Depends(get_session)) -> EventResponse:
    statement = await session.execute(select(CompanyEvent).where(CompanyEvent.id == event_id))
    db_event = statement.scalars().first()
    if not db_event:
        raise HTTPException(status_code=404, detail="Event with the specified ID not found")

    await session.execute(update(CompanyEvent).where(CompanyEvent.id == event_id)
                                        .values(
                                            title=event.title,
                                            description=event.description,
                                            source_url=event.source_url,
                                            priority=event.priority,
                                            status=event.status
                                        )
    )
    await session.commit()
    await session.refresh(db_event)

    return EventResponse(
        id=db_event.id,
        type=db_event.type,
        title=db_event.title,
        description=db_event.description,
        source_url=db_event.source_url,
        priority=db_event.priority,
        status=db_event.status,
        created_at=db_event.created_at,
        updated_at=db_event.updated_at
    )

@router.delete("/events/{event_id}")
async def delete_event(event_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> None:
    statement = await session.execute(select(CompanyEvent).where(CompanyEvent.id == event_id))
    db_event = statement.scalars().first()
    if not db_event:
        raise HTTPException(status_code=404, detail="Event with the specified ID not found")

    await session.delete(db_event)
    await session.commit()
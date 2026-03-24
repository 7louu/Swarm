from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from swarm.api.models.events import CreateEvent, EventResponse, UpdateEvent
from swarm.api.services.dependencies import get_session
import logging

router = APIRouter()

@router.post("/events")
async def create_event(event: CreateEvent, session: AsyncSession = Depends(get_session)) -> EventResponse:
    return EventResponse()

@router.get("/events")
async def get_events(session: AsyncSession = Depends(get_session)) -> list[EventResponse]:
    return []

@router.get("/events/{event_id}")
async def get_event_by_id(event_id: str, session: AsyncSession = Depends(get_session)) -> EventResponse:
    return EventResponse()

@router.patch("/events/{event_id}")
async def update_event(event_id: str, event: UpdateEvent, session: AsyncSession = Depends(get_session)) -> EventResponse:
    return EventResponse()

@router.delete("/events/{event_id}")
async def delete_event(event_id: str, session: AsyncSession = Depends(get_session)) -> None:
    pass
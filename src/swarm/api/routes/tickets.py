import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.tickets import (
    CreateTicketRequest,
    IntegrationRequiredResponse,
    TicketListResponse,
    TicketResponse,
    UpdateTicketRequest,
)
from swarm.database.models.user import User
from swarm.database.repositories.ticket_repository import (
    HubspotNotConnectedError,
    HubspotTicketRepository,
    TicketPriority,
    TicketStatus,
    make_ticket_repository,
)
from swarm.database.session import get_session
from swarm.integrations.hubspot.client import HubspotAuthError

router = APIRouter()


def _integration_required_error() -> HTTPException:
    payload = IntegrationRequiredResponse(
        message="Connect your HubSpot account to manage tickets.",
    )
    return HTTPException(status_code=409, detail=payload.model_dump())


async def _get_repo(request: Request, current_user: User, session: AsyncSession) -> HubspotTicketRepository:
    try:
        return await make_ticket_repository(current_user.id, session, request.app.state.hubspot_client)
    except HubspotNotConnectedError:
        raise _integration_required_error()


@asynccontextmanager
async def _hubspot_api():
    try:
        yield
    except HubspotAuthError:
        raise _integration_required_error()


@router.get("/tickets", response_model=TicketListResponse)
async def list_tickets(
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    assigned_to: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    after: Optional[str] = None,
) -> TicketListResponse:
    repo = await _get_repo(request, current_user, session)
    async with _hubspot_api():
        tickets, next_cursor = await repo.list(
            status=status,
            assigned_to=assigned_to,
            text_query=q,
            limit=limit,
            after=after,
        )
    if priority is not None:
        # HubSpot search has no native MEDIUM/URGENT distinction (URGENT is
        # encoded as HIGH+tag), so apply the priority filter client-side.
        tickets = [t for t in tickets if t.priority == priority]
    items = [TicketResponse.model_validate(t) for t in tickets]
    return TicketListResponse(
        items=items,
        next_cursor=next_cursor,
        has_more=next_cursor is not None,
    )


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
async def get_ticket(
    ticket_id: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TicketResponse:
    repo = await _get_repo(request, current_user, session)
    async with _hubspot_api():
        ticket = await repo.get(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return TicketResponse.model_validate(ticket)


@router.post("/tickets", response_model=TicketResponse, status_code=201)
async def create_ticket(
    payload: CreateTicketRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TicketResponse:
    repo = await _get_repo(request, current_user, session)
    async with _hubspot_api():
        ticket = await repo.create(
            title=payload.title,
            description=payload.description,
            priority=payload.priority,
        )
    logging.info("ticket %s created by user %s", ticket.id, current_user.id)
    return TicketResponse.model_validate(ticket)


@router.patch("/tickets/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: str,
    update: UpdateTicketRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TicketResponse:
    repo = await _get_repo(request, current_user, session)
    async with _hubspot_api():
        ticket = await repo.update(
            ticket_id,
            status=update.status,
            priority=update.priority,
            notes_to_append=update.notes_to_append,
        )
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    logging.info("ticket %s updated by user %s", ticket_id, current_user.id)
    return TicketResponse.model_validate(ticket)

from __future__ import annotations

import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.tickets import (
    TicketListResponse,
    TicketResponse,
    UpdateTicketRequest,
)
from swarm.api.services.workspace import (
    DEFAULT_PAGE_SIZE,
    apply_sort,
    apply_text_search,
    build_owner_map,
    clamp_pagination,
    count_total,
    paginate,
)
from swarm.database.models.ticket import Ticket, TicketPriority, TicketStatus
from swarm.database.models.user import User, UserRole
from swarm.database.scoping import scope_to_owner
from swarm.database.session import get_session

router = APIRouter()

_SORT_FIELDS = {"created_at", "updated_at", "priority", "status"}


def _to_response(ticket: Ticket, owner_map: dict[uuid.UUID, object]) -> TicketResponse:
    response = TicketResponse.model_validate(ticket)
    owner = owner_map.get(ticket.owner_id)
    if owner is not None:
        response.owner = owner  # type: ignore[assignment]
    return response


@router.get("/tickets", response_model=TicketListResponse)
async def list_tickets(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    status: Optional[TicketStatus] = None,
    priority: Optional[TicketPriority] = None,
    assigned_to: Optional[str] = None,
    q: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1),
    sort: str = "created_at",
    order: str = "desc",
) -> TicketListResponse:
    page, page_size = clamp_pagination(page, page_size)
    stmt = select(Ticket)
    stmt = scope_to_owner(stmt, Ticket, current_user)
    if status is not None:
        stmt = stmt.where(Ticket.status == status)
    if priority is not None:
        stmt = stmt.where(Ticket.priority == priority)
    if assigned_to:
        stmt = stmt.where(Ticket.assigned_to == assigned_to)
    stmt = apply_text_search(stmt, q, [Ticket.title, Ticket.description])

    total = await count_total(session, stmt, Ticket)
    stmt = apply_sort(stmt, Ticket, sort, order, _SORT_FIELDS)
    stmt = paginate(stmt, page, page_size)

    result = await session.execute(stmt)
    tickets = list(result.scalars().all())
    owner_map = await build_owner_map(session, [t.owner_id for t in tickets], current_user)
    items = [_to_response(t, owner_map) for t in tickets]
    return TicketListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )


@router.get("/tickets/{ticket_id}", response_model=TicketResponse)
async def get_ticket(
    ticket_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TicketResponse:
    result = await session.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalars().first()
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    if current_user.role == UserRole.USER and ticket.owner_id != current_user.id:
        # Do not leak existence across owners.
        raise HTTPException(status_code=404, detail="Ticket not found")
    owner_map = await build_owner_map(session, [ticket.owner_id], current_user)
    return _to_response(ticket, owner_map)


@router.patch("/tickets/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: uuid.UUID,
    update: UpdateTicketRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TicketResponse:
    result = await session.execute(select(Ticket).where(Ticket.id == ticket_id))
    ticket = result.scalars().first()
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")

    is_admin = current_user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN)
    is_owner = ticket.owner_id == current_user.id
    if not is_admin and not is_owner:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if update.assigned_to is not None and not is_admin:
        raise HTTPException(status_code=403, detail="Only admins can reassign tickets")

    changes = update.model_dump(exclude_unset=True)
    notes = changes.pop("notes_to_append", None)
    for key, value in changes.items():
        setattr(ticket, key, value)
    if notes:
        existing = ticket.description or ""
        separator = "\n\n" if existing else ""
        ticket.description = f"{existing}{separator}{notes}"

    await session.commit()
    await session.refresh(ticket)
    logging.info("ticket %s updated by user %s", ticket_id, current_user.id)
    owner_map = await build_owner_map(session, [ticket.owner_id], current_user)
    return _to_response(ticket, owner_map)

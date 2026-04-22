"""Ticket repository abstraction.

The abstract `TicketRepository` defines the ticket CRUD surface used by the
support agent tools. `DbTicketRepository` is the v1 SQLAlchemy implementation
backed by the local `ticket` table. A future `HubspotTicketRepository` (L24)
will implement the same interface against the HubSpot API without requiring
changes to the agent tools.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.models.ticket import Ticket, TicketPriority, TicketStatus


class TicketRepository(ABC):
    """Abstract ticket repository; see module docstring."""

    @abstractmethod
    async def create(
        self,
        *,
        owner_id: UUID,
        title: str,
        description: str,
        priority: TicketPriority,
    ) -> Ticket: ...

    @abstractmethod
    async def get(self, ticket_id: UUID, *, owner_id: Optional[UUID] = None) -> Optional[Ticket]: ...

    @abstractmethod
    async def list(
        self,
        *,
        owner_id: Optional[UUID] = None,
        status: Optional[TicketStatus] = None,
        assigned_to: Optional[str] = None,
        limit: int = 20,
    ) -> list[Ticket]: ...

    @abstractmethod
    async def update(
        self,
        ticket_id: UUID,
        *,
        owner_id: Optional[UUID] = None,
        status: Optional[TicketStatus] = None,
        notes_to_append: Optional[str] = None,
    ) -> Optional[Ticket]: ...

    @abstractmethod
    async def escalate(
        self,
        ticket_id: UUID,
        *,
        reason: str,
        owner_id: Optional[UUID] = None,
    ) -> Optional[Ticket]: ...


class DbTicketRepository(TicketRepository):
    """SQLAlchemy-backed ticket repository (v1)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        *,
        owner_id: UUID,
        title: str,
        description: str,
        priority: TicketPriority,
    ) -> Ticket:
        ticket = Ticket(
            owner_id=owner_id,
            title=title,
            description=description,
            priority=priority,
            status=TicketStatus.OPEN,
        )
        self.session.add(ticket)
        await self.session.commit()
        await self.session.refresh(ticket)
        return ticket

    async def get(self, ticket_id: UUID, *, owner_id: Optional[UUID] = None) -> Optional[Ticket]:
        stmt = select(Ticket).where(Ticket.id == ticket_id)
        if owner_id is not None:
            stmt = stmt.where(Ticket.owner_id == owner_id)
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def list(
        self,
        *,
        owner_id: Optional[UUID] = None,
        status: Optional[TicketStatus] = None,
        assigned_to: Optional[str] = None,
        limit: int = 20,
    ) -> list[Ticket]:
        stmt = select(Ticket)
        if owner_id is not None:
            stmt = stmt.where(Ticket.owner_id == owner_id)
        if status is not None:
            stmt = stmt.where(Ticket.status == status)
        if assigned_to is not None:
            stmt = stmt.where(Ticket.assigned_to == assigned_to)
        stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update(
        self,
        ticket_id: UUID,
        *,
        owner_id: Optional[UUID] = None,
        status: Optional[TicketStatus] = None,
        notes_to_append: Optional[str] = None,
    ) -> Optional[Ticket]:
        ticket = await self.get(ticket_id, owner_id=owner_id)
        if ticket is None:
            return None
        if status is not None:
            ticket.status = status
        if notes_to_append is not None:
            ticket.description = (ticket.description or "") + f"\n[NOTE] {notes_to_append}"
        await self.session.commit()
        await self.session.refresh(ticket)
        return ticket

    async def escalate(
        self,
        ticket_id: UUID,
        *,
        reason: str,
        owner_id: Optional[UUID] = None,
    ) -> Optional[Ticket]:
        ticket = await self.get(ticket_id, owner_id=owner_id)
        if ticket is None:
            return None
        ticket.priority = TicketPriority.URGENT
        ticket.description = (ticket.description or "") + f"\n[ESCALATION] {reason}"
        await self.session.commit()
        await self.session.refresh(ticket)
        return ticket

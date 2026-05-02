"""Ticket management tools for support agents.

Uses `TicketRepository` so the storage backend can be swapped (e.g. HubSpot)
without touching tool logic. Every tool scopes reads and writes to the
authenticated `user_id` carried on the tool instance.
"""

from typing import Optional, Type
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError

from swarm.database.models.ticket import TicketPriority, TicketStatus
from swarm.database.repositories.ticket_repository import DbTicketRepository, TicketRepository
from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse


def _build_repo(tool: SwarmBaseTool) -> TicketRepository:
    """Default repository factory; uses the tool's bound session."""
    return DbTicketRepository(tool.session)


class CreateTicketInput(BaseModel):
    title: str = Field(description="The ticket title/subject.", min_length=1, max_length=255)
    description: str = Field(description="Detailed description of the ticket.", min_length=1, max_length=5000)
    priority: TicketPriority = Field(
        default=TicketPriority.MEDIUM, description="Priority level: low, medium, high, urgent."
    )


class CreateTicketTool(SwarmBaseTool):
    name: str = "create_ticket"
    description: str = "Create a new support ticket. Status is auto-assigned to 'open'."
    args_schema: Type[BaseModel] = CreateTicketInput
    tags: list = ["database_write", "ticket_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self, title: str, description: str, priority: TicketPriority = TicketPriority.MEDIUM
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo = _build_repo(self)
            ticket = await repo.create(
                owner_id=self.user_id,
                title=title,
                description=description,
                priority=priority,
            )
            return self._build_success_response(
                data={
                    "ticket_id": str(ticket.id),
                    "title": ticket.title,
                    "status": ticket.status.value,
                    "priority": ticket.priority.value,
                }
            )
        except IntegrityError as e:
            await self.session.rollback()
            return self._build_error_response(f"Constraint violation creating ticket: {str(e.orig)}")
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to create ticket: {str(e)}")


class UpdateTicketInput(BaseModel):
    ticket_id: UUID = Field(description="The ticket ID to update.")
    status: Optional[TicketStatus] = Field(default=None, description="New status: open, in_progress, resolved, closed.")
    notes: Optional[str] = Field(
        default=None, description="Additional notes to append to description.", max_length=2000
    )


class UpdateTicketTool(SwarmBaseTool):
    name: str = "update_ticket"
    description: str = "Update an existing support ticket status and/or add notes."
    args_schema: Type[BaseModel] = UpdateTicketInput
    tags: list = ["database_write", "ticket_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self, ticket_id: UUID, status: Optional[TicketStatus] = None, notes: Optional[str] = None
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo = _build_repo(self)
            ticket = await repo.update(
                ticket_id,
                owner_id=self.user_id,
                status=status,
                notes_to_append=notes,
            )
            if ticket is None:
                return self._build_error_response(f"Ticket not found: {ticket_id}")

            return self._build_success_response(
                data={
                    "ticket_id": str(ticket.id),
                    "title": ticket.title,
                    "status": ticket.status.value,
                    "priority": ticket.priority.value,
                }
            )
        except IntegrityError as e:
            await self.session.rollback()
            return self._build_error_response(f"Constraint violation updating ticket: {str(e.orig)}")
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to update ticket: {str(e)}")


class ListTicketsInput(BaseModel):
    status: Optional[TicketStatus] = Field(
        default=None, description="Filter by status: open, in_progress, resolved, closed."
    )
    assigned_to: Optional[str] = Field(default=None, description="Filter by assigned user.")
    limit: int = Field(default=20, description="Maximum results to return.", ge=1, le=100)


class ListTicketsTool(SwarmBaseTool):
    name: str = "list_tickets"
    description: str = "List support tickets with optional filters by status and assigned user."
    args_schema: Type[BaseModel] = ListTicketsInput
    tags: list = ["database_read", "ticket_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self, status: Optional[TicketStatus] = None, assigned_to: Optional[str] = None, limit: int = 20
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo = _build_repo(self)
            tickets = await repo.list(
                owner_id=self.user_id,
                status=status,
                assigned_to=assigned_to,
                limit=limit + 1,
            )
            has_more = len(tickets) > limit
            if has_more:
                tickets = tickets[:limit]
            return self._build_success_response(
                data={
                    "tickets": [
                        {
                            "ticket_id": str(t.id),
                            "title": t.title,
                            "status": t.status.value,
                            "priority": t.priority.value,
                            "assigned_to": t.assigned_to,
                        }
                        for t in tickets
                    ],
                    "total": len(tickets),
                },
                has_more=has_more,
            )
        except Exception as e:
            return self._build_error_response(f"Failed to list tickets: {str(e)}")


class EscalateTicketInput(BaseModel):
    ticket_id: UUID = Field(description="The ticket ID to escalate.")
    reason: str = Field(description="Reason for escalation.", min_length=1, max_length=1000)


class EscalateTicketTool(SwarmBaseTool):
    name: str = "escalate_ticket"
    description: str = "Escalate a ticket by setting priority to URGENT and adding a reason note."
    args_schema: Type[BaseModel] = EscalateTicketInput
    tags: list = ["database_write", "ticket_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(self, ticket_id: UUID, reason: str) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo = _build_repo(self)
            ticket = await repo.escalate(ticket_id, reason=reason, owner_id=self.user_id)
            if ticket is None:
                return self._build_error_response(f"Ticket not found: {ticket_id}")

            return self._build_success_response(
                data={
                    "ticket_id": str(ticket.id),
                    "title": ticket.title,
                    "priority": ticket.priority.value,
                    "escalation_reason": reason,
                }
            )
        except IntegrityError as e:
            await self.session.rollback()
            return self._build_error_response(f"Constraint violation escalating ticket: {str(e.orig)}")
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to escalate ticket: {str(e)}")

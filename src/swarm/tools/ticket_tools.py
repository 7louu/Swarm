"""Ticket management tools for support agents."""

from typing import Optional, Type

from pydantic import BaseModel, ConfigDict, Field

from swarm.database.repositories.ticket_repository import (
    HubspotNotConnectedError,
    HubspotTicketRepository,
    TicketPriority,
    TicketStatus,
    make_ticket_repository,
)
from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse

_NOT_CONNECTED_MESSAGE = "HubSpot is not connected. Open Studio > Integrations and connect HubSpot to manage tickets."


async def _build_repo(tool: SwarmBaseTool) -> HubspotTicketRepository:
    return await make_ticket_repository(tool.user_id, tool.session, tool.hubspot_client)


class CreateTicketInput(BaseModel):
    title: str = Field(description="The ticket title/subject.", min_length=1, max_length=255)
    description: str = Field(description="Detailed description of the ticket.", min_length=1, max_length=5000)
    priority: TicketPriority = Field(
        default=TicketPriority.MEDIUM, description="Priority level: low, medium, high, urgent."
    )


class CreateTicketTool(SwarmBaseTool):
    name: str = "create_ticket"
    description: str = "Create a new support ticket in HubSpot. Status is auto-assigned to 'open'."
    args_schema: Type[BaseModel] = CreateTicketInput
    tags: list = ["hubspot_write", "ticket_management"]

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
            repo = await _build_repo(self)
            ticket = await repo.create(title=title, description=description, priority=priority)
            return self._build_success_response(
                data={
                    "ticket_id": ticket.id,
                    "title": ticket.title,
                    "status": ticket.status.value,
                    "priority": ticket.priority.value,
                }
            )
        except HubspotNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to create ticket: {e}")


class UpdateTicketInput(BaseModel):
    ticket_id: str = Field(description="The HubSpot ticket ID to update.")
    status: Optional[TicketStatus] = Field(default=None, description="New status: open, in_progress, resolved, closed.")
    notes: Optional[str] = Field(
        default=None, description="Additional notes to append to description.", max_length=2000
    )


class UpdateTicketTool(SwarmBaseTool):
    name: str = "update_ticket"
    description: str = "Update an existing HubSpot support ticket status and/or add notes."
    args_schema: Type[BaseModel] = UpdateTicketInput
    tags: list = ["hubspot_write", "ticket_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self, ticket_id: str, status: Optional[TicketStatus] = None, notes: Optional[str] = None
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo = await _build_repo(self)
            ticket = await repo.update(ticket_id, status=status, notes_to_append=notes)
            if ticket is None:
                return self._build_error_response(f"Ticket not found: {ticket_id}")

            return self._build_success_response(
                data={
                    "ticket_id": ticket.id,
                    "title": ticket.title,
                    "status": ticket.status.value,
                    "priority": ticket.priority.value,
                }
            )
        except HubspotNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to update ticket: {e}")


class ListTicketsInput(BaseModel):
    status: Optional[TicketStatus] = Field(
        default=None, description="Filter by status: open, in_progress, resolved, closed."
    )
    assigned_to: Optional[str] = Field(default=None, description="Filter by HubSpot owner ID.")
    limit: int = Field(default=20, description="Maximum results to return.", ge=1, le=100)


class ListTicketsTool(SwarmBaseTool):
    name: str = "list_tickets"
    description: str = "List HubSpot tickets with optional filters by status and assigned user."
    args_schema: Type[BaseModel] = ListTicketsInput
    tags: list = ["hubspot_read", "ticket_management"]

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
            repo = await _build_repo(self)
            tickets, next_cursor = await repo.list(status=status, assigned_to=assigned_to, limit=limit)
            return self._build_success_response(
                data={
                    "tickets": [
                        {
                            "ticket_id": t.id,
                            "title": t.title,
                            "status": t.status.value,
                            "priority": t.priority.value,
                            "assigned_to": t.assigned_to,
                        }
                        for t in tickets
                    ],
                    "total": len(tickets),
                    "next_cursor": next_cursor,
                },
                has_more=next_cursor is not None,
            )
        except HubspotNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to list tickets: {e}")


class EscalateTicketInput(BaseModel):
    ticket_id: str = Field(description="The HubSpot ticket ID to escalate.")
    reason: str = Field(description="Reason for escalation.", min_length=1, max_length=1000)


class EscalateTicketTool(SwarmBaseTool):
    name: str = "escalate_ticket"
    description: str = "Escalate a HubSpot ticket by setting priority to URGENT and adding a reason note."
    args_schema: Type[BaseModel] = EscalateTicketInput
    tags: list = ["hubspot_write", "ticket_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(self, ticket_id: str, reason: str) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            repo = await _build_repo(self)
            ticket = await repo.escalate(ticket_id, reason=reason)
            if ticket is None:
                return self._build_error_response(f"Ticket not found: {ticket_id}")

            return self._build_success_response(
                data={
                    "ticket_id": ticket.id,
                    "title": ticket.title,
                    "priority": ticket.priority.value,
                    "escalation_reason": reason,
                }
            )
        except HubspotNotConnectedError:
            return self._build_error_response(_NOT_CONNECTED_MESSAGE)
        except Exception as e:
            return self._build_error_response(f"Failed to escalate ticket: {e}")

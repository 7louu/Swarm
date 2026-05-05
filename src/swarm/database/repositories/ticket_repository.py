from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class TicketStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


@dataclass
class TicketDTO:
    id: str
    title: str
    description: Optional[str]
    status: TicketStatus
    priority: TicketPriority
    assigned_to: Optional[str] = None
    due_date: Optional[date] = None
    tags: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class HubspotNotConnectedError(Exception):
    """Raised when the requesting user has no active HubSpot credential."""


class TicketRepository(ABC):
    @abstractmethod
    async def create(
        self,
        *,
        title: str,
        description: str,
        priority: TicketPriority,
    ) -> TicketDTO: ...

    @abstractmethod
    async def get(self, ticket_id: str) -> Optional[TicketDTO]: ...

    @abstractmethod
    async def list(
        self,
        *,
        status: Optional[TicketStatus] = None,
        assigned_to: Optional[str] = None,
        text_query: Optional[str] = None,
        limit: int = 20,
        after: Optional[str] = None,
    ) -> tuple[list[TicketDTO], Optional[str]]: ...

    @abstractmethod
    async def update(
        self,
        ticket_id: str,
        *,
        status: Optional[TicketStatus] = None,
        priority: Optional[TicketPriority] = None,
        notes_to_append: Optional[str] = None,
    ) -> Optional[TicketDTO]: ...

    @abstractmethod
    async def escalate(
        self,
        ticket_id: str,
        *,
        reason: str,
    ) -> Optional[TicketDTO]: ...


class HubspotTicketRepository(TicketRepository):
    """Concrete `TicketRepository` backed by HubSpot CRM v3.

    A repository instance is bound to a single user's `access_token`; do
    not share across users.
    """

    def __init__(self, hubspot_client, access_token: str):
        # `hubspot_client` is `HubspotClient`
        self._client = hubspot_client
        self._token = access_token

    async def create(
        self,
        *,
        title: str,
        description: str,
        priority: TicketPriority,
    ) -> TicketDTO:
        from swarm.integrations.hubspot.mappers import (
            TICKET_PROPS,
            build_create_properties,
            to_dto,
        )

        props = build_create_properties(title=title, description=description, priority=priority)
        created = await self._client.create_ticket(self._token, props)
        # Re-fetch with the canonical property list so the DTO is fully
        # populated regardless of HubSpot's default response shape.
        full = await self._client.get_ticket(self._token, str(created["id"]), TICKET_PROPS)
        return to_dto(full)

    async def get(self, ticket_id: str) -> Optional[TicketDTO]:
        from swarm.integrations.hubspot.client import HubspotApiError
        from swarm.integrations.hubspot.mappers import TICKET_PROPS, to_dto

        try:
            payload = await self._client.get_ticket(self._token, ticket_id, TICKET_PROPS)
        except HubspotApiError as exc:
            if "404" in str(exc):
                return None
            raise
        return to_dto(payload)

    async def list(
        self,
        *,
        status: Optional[TicketStatus] = None,
        assigned_to: Optional[str] = None,
        text_query: Optional[str] = None,
        limit: int = 20,
        after: Optional[str] = None,
    ) -> tuple[list[TicketDTO], Optional[str]]:
        from swarm.integrations.hubspot.mappers import (
            STATUS_TO_HUBSPOT_STAGE,
            TICKET_PROPS,
            to_dto,
        )

        if status is not None or assigned_to is not None or text_query:
            filters: list[dict] = []
            if status is not None:
                filters.append(
                    {
                        "propertyName": "hs_pipeline_stage",
                        "operator": "EQ",
                        "value": STATUS_TO_HUBSPOT_STAGE[status],
                    }
                )
            if assigned_to is not None:
                filters.append({"propertyName": "hubspot_owner_id", "operator": "EQ", "value": assigned_to})
            if text_query:
                filters.append({"propertyName": "subject", "operator": "CONTAINS_TOKEN", "value": text_query})
            payload = await self._client.search_tickets(
                self._token,
                filter_groups=[{"filters": filters}] if filters else [],
                properties=TICKET_PROPS,
                limit=limit,
                after=after,
            )
        else:
            payload = await self._client.list_tickets(self._token, properties=TICKET_PROPS, limit=limit, after=after)

        results = [to_dto(item) for item in payload.get("results", [])]
        next_cursor = payload.get("paging", {}).get("next", {}).get("after") if payload.get("paging") else None
        return results, next_cursor

    async def update(
        self,
        ticket_id: str,
        *,
        status: Optional[TicketStatus] = None,
        priority: Optional[TicketPriority] = None,
        notes_to_append: Optional[str] = None,
    ) -> Optional[TicketDTO]:
        from swarm.integrations.hubspot.mappers import (
            TICKET_PROPS,
            build_update_properties,
            to_dto,
        )

        existing = await self.get(ticket_id)
        if existing is None:
            return None

        new_description = existing.description
        if notes_to_append:
            existing_text = existing.description or ""
            separator = "\n\n" if existing_text else ""
            new_description = f"{existing_text}{separator}[NOTE] {notes_to_append}"

        props = build_update_properties(
            status=status,
            priority=priority,
            description=new_description if notes_to_append else None,
        )
        if not props:
            return existing
        await self._client.update_ticket(self._token, ticket_id, props)
        full = await self._client.get_ticket(self._token, ticket_id, TICKET_PROPS)
        return to_dto(full)

    async def escalate(self, ticket_id: str, *, reason: str) -> Optional[TicketDTO]:
        from swarm.integrations.hubspot.mappers import (
            TICKET_PROPS,
            URGENT_TAG,
            build_update_properties,
            to_dto,
        )

        existing = await self.get(ticket_id)
        if existing is None:
            return None

        existing_text = existing.description or ""
        separator = "\n\n" if existing_text else ""
        new_description = f"{existing_text}{separator}[ESCALATION] {reason}"
        new_tags = list(existing.tags)
        if URGENT_TAG not in new_tags:
            new_tags.append(URGENT_TAG)

        props = build_update_properties(
            priority=TicketPriority.URGENT,
            description=new_description,
            tags=new_tags,
        )
        await self._client.update_ticket(self._token, ticket_id, props)
        full = await self._client.get_ticket(self._token, ticket_id, TICKET_PROPS)
        return to_dto(full)


async def make_ticket_repository(
    user_id: UUID,
    session: AsyncSession,
    hubspot_client,
) -> HubspotTicketRepository:
    if hubspot_client is None:
        raise HubspotNotConnectedError("HubSpot integration is not configured on this server.")

    # Local import to avoid model registration side effects at module import.
    from swarm.database.models.hubspot_credential import HubspotCredential

    result = await session.execute(
        select(HubspotCredential).where(
            HubspotCredential.user_id == user_id,
            HubspotCredential.is_active.is_(True),
        )
    )
    credential = result.scalars().first()
    if credential is None:
        raise HubspotNotConnectedError("User has not connected a HubSpot account.")

    return HubspotTicketRepository(hubspot_client, credential.access_token)

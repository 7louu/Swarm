from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.repositories.ticket_repository import (
    HubspotNotConnectedError,
    _ensure_valid_hubspot_token,
)


class LeadSource(str, Enum):
    LNKD = "linkedin"
    WEB = "website"
    REF = "referral"
    EVT = "event"
    OTH = "other"


class LeadStatus(str, Enum):
    NEW = "new"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    CONVERTED = "converted"
    LOST = "lost"


@dataclass
class LeadDTO:
    id: str
    name: str
    email: Optional[str] = None
    company: Optional[str] = None
    linkedin_url: Optional[str] = None
    phone: Optional[str] = None
    source: LeadSource = LeadSource.OTH
    status: LeadStatus = LeadStatus.NEW
    notes: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class HubspotLeadRepository:
    def __init__(self, hubspot_client, access_token: str):
        # `hubspot_client` is `HubspotClient`
        self._client = hubspot_client
        self._token = access_token

    async def create(
        self,
        *,
        name: str,
        email: Optional[str],
        company: Optional[str],
        source: LeadSource,
        notes: Optional[str] = None,
        linkedin_url: Optional[str] = None,
        phone: Optional[str] = None,
    ) -> LeadDTO:
        from swarm.integrations.hubspot.lead_mappers import (
            CONTACT_PROPS,
            build_create_properties,
            to_dto,
        )

        props = build_create_properties(
            name=name,
            email=email,
            company=company,
            source=source,
            notes=notes,
            linkedin_url=linkedin_url,
            phone=phone,
        )
        created = await self._client.create_contact(self._token, props)
        full = await self._client.get_contact(self._token, str(created["id"]), CONTACT_PROPS)
        return to_dto(full)

    async def get(self, lead_id: str) -> Optional[LeadDTO]:
        from swarm.integrations.hubspot.client import HubspotApiError
        from swarm.integrations.hubspot.lead_mappers import CONTACT_PROPS, to_dto

        try:
            payload = await self._client.get_contact(self._token, lead_id, CONTACT_PROPS)
        except HubspotApiError as exc:
            if "404" in str(exc):
                return None
            raise
        return to_dto(payload)

    async def list(
        self,
        *,
        status: Optional[LeadStatus] = None,
        source: Optional[LeadSource] = None,
        text_query: Optional[str] = None,
        limit: int = 20,
        after: Optional[str] = None,
    ) -> tuple[list[LeadDTO], Optional[str]]:
        from swarm.integrations.hubspot.lead_mappers import (
            CONTACT_PROPS,
            LOST_LEAD_STATUS,
            SOURCE_PROPERTY,
            SOURCE_TO_HUBSPOT,
            STATUS_TO_LIFECYCLESTAGE,
            to_dto,
        )

        if status is not None or source is not None or text_query:
            filters: list[dict] = []
            if status is not None:
                if status is LeadStatus.LOST:
                    filters.append({"propertyName": "hs_lead_status", "operator": "EQ", "value": LOST_LEAD_STATUS})
                else:
                    filters.append(
                        {
                            "propertyName": "lifecyclestage",
                            "operator": "EQ",
                            "value": STATUS_TO_LIFECYCLESTAGE[status],
                        }
                    )
            if source is not None:
                filters.append({"propertyName": SOURCE_PROPERTY, "operator": "EQ", "value": SOURCE_TO_HUBSPOT[source]})
            if text_query:
                filters.append({"propertyName": "email", "operator": "CONTAINS_TOKEN", "value": text_query})
            payload = await self._client.search_contacts(
                self._token,
                filter_groups=[{"filters": filters}] if filters else [],
                properties=CONTACT_PROPS,
                limit=limit,
                after=after,
            )
        else:
            payload = await self._client.list_contacts(self._token, properties=CONTACT_PROPS, limit=limit, after=after)

        results = [to_dto(item) for item in payload.get("results", [])]
        next_cursor = payload.get("paging", {}).get("next", {}).get("after") if payload.get("paging") else None
        return results, next_cursor

    async def update(
        self,
        lead_id: str,
        *,
        status: Optional[LeadStatus] = None,
        notes_to_append: Optional[str] = None,
    ) -> Optional[LeadDTO]:
        from swarm.integrations.hubspot.lead_mappers import (
            CONTACT_PROPS,
            build_update_properties,
            to_dto,
        )

        existing = await self.get(lead_id)
        if existing is None:
            return None

        new_notes = existing.notes
        if notes_to_append:
            existing_text = existing.notes or ""
            separator = "\n" if existing_text else ""
            new_notes = f"{existing_text}{separator}{notes_to_append}"

        props = build_update_properties(
            status=status,
            notes=new_notes if notes_to_append else None,
        )
        if not props:
            return existing
        await self._client.update_contact(self._token, lead_id, props)
        full = await self._client.get_contact(self._token, lead_id, CONTACT_PROPS)
        return to_dto(full)

    async def qualify(self, lead_id: str, *, reason: str) -> Optional[LeadDTO]:
        from swarm.integrations.hubspot.lead_mappers import (
            CONTACT_PROPS,
            build_update_properties,
            to_dto,
        )

        existing = await self.get(lead_id)
        if existing is None:
            return None

        existing_text = existing.notes or ""
        separator = "\n" if existing_text else ""
        new_notes = f"{existing_text}{separator}[QUALIFIED] {reason}"

        props = build_update_properties(status=LeadStatus.QUALIFIED, notes=new_notes)
        await self._client.update_contact(self._token, lead_id, props)
        full = await self._client.get_contact(self._token, lead_id, CONTACT_PROPS)
        return to_dto(full)


async def make_lead_repository(
    user_id: UUID,
    session: AsyncSession,
    hubspot_client,
) -> HubspotLeadRepository:
    if hubspot_client is None:
        raise HubspotNotConnectedError("HubSpot integration is not configured on this server.")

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

    access_token = await _ensure_valid_hubspot_token(credential, hubspot_client, session)
    return HubspotLeadRepository(hubspot_client, access_token)

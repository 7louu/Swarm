import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.integrations import (
    IntegrationConnection,
    IntegrationListResponse,
    IntegrationResponse,
    IntegrationSite,
)
from swarm.database.models.google_calendar_credential import GoogleCalendarCredential
from swarm.database.models.hubspot_credential import HubspotCredential
from swarm.database.models.jira_credential import JiraCredential
from swarm.database.models.linkedin_credential import LinkedinCredential
from swarm.database.models.user import User
from swarm.database.session import get_session
from swarm.integrations.registry import (
    IntegrationProvider,
    IntegrationStatus,
    get_provider,
    get_providers,
)

router = APIRouter()


def _empty_connection() -> IntegrationConnection:
    return IntegrationConnection(connected=False)


def _provider_to_response(provider: IntegrationProvider, connection: IntegrationConnection) -> IntegrationResponse:
    return IntegrationResponse(
        id=provider.id,
        name=provider.name,
        category=provider.category,
        status=provider.status,
        auth_type=provider.auth_type,
        description=provider.description,
        logo_slug=provider.logo_slug,
        scopes=list(provider.scopes),
        docs_url=provider.docs_url,
        connection=connection,
    )


async def _linkedin_connection(session: AsyncSession, user_id) -> IntegrationConnection:
    result = await session.execute(
        select(LinkedinCredential).where(
            LinkedinCredential.user_id == user_id,
            LinkedinCredential.is_active.is_(True),
        )
    )
    credential = result.scalars().first()
    if not credential:
        return _empty_connection()
    return IntegrationConnection(
        connected=True,
        account_name=credential.linkedin_username,
        connected_at=credential.created_at,
    )


async def _hubspot_connection(session: AsyncSession, user_id) -> IntegrationConnection:
    result = await session.execute(
        select(HubspotCredential).where(
            HubspotCredential.user_id == user_id,
            HubspotCredential.is_active.is_(True),
        )
    )
    credential = result.scalars().first()
    if not credential:
        return _empty_connection()
    return IntegrationConnection(
        connected=True,
        account_name=credential.hub_domain or credential.hub_id,
        connected_at=credential.created_at,
    )


async def _atlassian_connection(session: AsyncSession, user_id) -> IntegrationConnection:
    result = await session.execute(
        select(JiraCredential).where(
            JiraCredential.user_id == user_id,
            JiraCredential.is_active.is_(True),
        )
    )
    credential = result.scalars().first()
    if not credential:
        return _empty_connection()
    raw_sites = list(credential.accessible_sites or [])
    sites = [
        IntegrationSite(
            cloud_id=str(s.get("cloud_id") or ""),
            url=s.get("url"),
            name=s.get("name"),
            avatar_url=s.get("avatar_url"),
            scopes=list(s.get("scopes") or []),
        )
        for s in raw_sites
        if s.get("cloud_id")
    ]
    primary = sites[0] if sites else None
    return IntegrationConnection(
        connected=True,
        account_name=(primary.name or primary.url) if primary else None,
        connected_at=credential.created_at,
        sites=sites or None,
    )


async def _google_calendar_connection(session: AsyncSession, user_id) -> IntegrationConnection:
    result = await session.execute(
        select(GoogleCalendarCredential).where(
            GoogleCalendarCredential.user_id == user_id,
            GoogleCalendarCredential.is_active.is_(True),
        )
    )
    credential = result.scalars().first()
    if not credential:
        return _empty_connection()
    return IntegrationConnection(
        connected=True,
        account_name=credential.google_email,
        connected_at=credential.created_at,
    )


@router.get("/integrations", response_model=IntegrationListResponse)
async def list_integrations(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> IntegrationListResponse:
    """Return all providers with the current user's connection status."""
    linkedin_conn = await _linkedin_connection(session, current_user.id)
    hubspot_conn = await _hubspot_connection(session, current_user.id)
    atlassian_conn = await _atlassian_connection(session, current_user.id)
    google_calendar_conn = await _google_calendar_connection(session, current_user.id)
    responses: list[IntegrationResponse] = []
    for provider in get_providers():
        if provider.id == "linkedin":
            connection = linkedin_conn
        elif provider.id == "hubspot":
            connection = hubspot_conn
        elif provider.id == "atlassian":
            connection = atlassian_conn
        elif provider.id == "google_calendar":
            connection = google_calendar_conn
        else:
            connection = _empty_connection()
        responses.append(_provider_to_response(provider, connection))
    return IntegrationListResponse(integrations=responses)


@router.get("/integrations/{provider_id}", response_model=IntegrationResponse)
async def get_integration(
    provider_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> IntegrationResponse:
    provider = get_provider(provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="Unknown integration provider")
    if provider.id == "linkedin":
        connection = await _linkedin_connection(session, current_user.id)
    elif provider.id == "hubspot":
        connection = await _hubspot_connection(session, current_user.id)
    elif provider.id == "atlassian":
        connection = await _atlassian_connection(session, current_user.id)
    elif provider.id == "google_calendar":
        connection = await _google_calendar_connection(session, current_user.id)
    else:
        connection = _empty_connection()
    return _provider_to_response(provider, connection)


@router.delete("/integrations/linkedin", status_code=204)
async def disconnect_linkedin(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    provider = get_provider("linkedin")
    if provider is None or provider.status != IntegrationStatus.LIVE:
        raise HTTPException(status_code=404, detail="Integration not available")

    await session.execute(
        update(LinkedinCredential)
        .where(
            LinkedinCredential.user_id == current_user.id,
            LinkedinCredential.is_active.is_(True),
        )
        .values(is_active=False)
    )
    await session.commit()
    logging.info("User %s disconnected LinkedIn", current_user.id)
    return None


@router.delete("/integrations/hubspot", status_code=204)
async def disconnect_hubspot(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    provider = get_provider("hubspot")
    if provider is None or provider.status != IntegrationStatus.LIVE:
        raise HTTPException(status_code=404, detail="Integration not available")

    await session.execute(
        update(HubspotCredential)
        .where(
            HubspotCredential.user_id == current_user.id,
            HubspotCredential.is_active.is_(True),
        )
        .values(is_active=False)
    )
    await session.commit()
    logging.info("User %s disconnected HubSpot", current_user.id)
    return None


@router.delete("/integrations/atlassian", status_code=204)
async def disconnect_atlassian(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    provider = get_provider("atlassian")
    if provider is None or provider.status != IntegrationStatus.LIVE:
        raise HTTPException(status_code=404, detail="Integration not available")

    await session.execute(
        update(JiraCredential)
        .where(
            JiraCredential.user_id == current_user.id,
            JiraCredential.is_active.is_(True),
        )
        .values(is_active=False)
    )
    await session.commit()
    logging.info("User %s disconnected Atlassian", current_user.id)
    return None


@router.delete("/integrations/google_calendar", status_code=204)
async def disconnect_google_calendar(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    provider = get_provider("google_calendar")
    if provider is None or provider.status != IntegrationStatus.LIVE:
        raise HTTPException(status_code=404, detail="Integration not available")

    await session.execute(
        update(GoogleCalendarCredential)
        .where(
            GoogleCalendarCredential.user_id == current_user.id,
            GoogleCalendarCredential.is_active.is_(True),
        )
        .values(is_active=False)
    )
    await session.commit()
    logging.info("User %s disconnected Google Calendar", current_user.id)
    return None

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.leads import (
    CreateLeadRequest,
    IntegrationRequiredResponse,
    LeadListResponse,
    LeadResponse,
    UpdateLeadRequest,
)
from swarm.database.models.user import User
from swarm.database.repositories.lead_repository import (
    HubspotLeadRepository,
    LeadSource,
    LeadStatus,
    make_lead_repository,
)
from swarm.database.repositories.ticket_repository import HubspotNotConnectedError
from swarm.database.session import get_session
from swarm.integrations.hubspot.client import HubspotAuthError

router = APIRouter()


def _integration_required_error() -> HTTPException:
    payload = IntegrationRequiredResponse(
        message="Connect your HubSpot account to manage leads.",
    )
    return HTTPException(status_code=409, detail=payload.model_dump())


async def _get_repo(request: Request, current_user: User, session: AsyncSession) -> HubspotLeadRepository:
    try:
        return await make_lead_repository(current_user.id, session, request.app.state.hubspot_client)
    except HubspotNotConnectedError:
        raise _integration_required_error()


@asynccontextmanager
async def _hubspot_api():
    try:
        yield
    except HubspotAuthError:
        raise _integration_required_error()


@router.get("/leads", response_model=LeadListResponse)
async def list_leads(
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    status: Optional[LeadStatus] = None,
    source: Optional[LeadSource] = None,
    q: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    after: Optional[str] = None,
) -> LeadListResponse:
    repo = await _get_repo(request, current_user, session)
    async with _hubspot_api():
        leads, next_cursor = await repo.list(
            status=status,
            source=source,
            text_query=q,
            limit=limit,
            after=after,
        )
    items = [LeadResponse.model_validate(lead) for lead in leads]
    return LeadListResponse(
        items=items,
        next_cursor=next_cursor,
        has_more=next_cursor is not None,
    )


@router.get("/leads/{lead_id}", response_model=LeadResponse)
async def get_lead(
    lead_id: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    repo = await _get_repo(request, current_user, session)
    async with _hubspot_api():
        lead = await repo.get(lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return LeadResponse.model_validate(lead)


@router.post("/leads", response_model=LeadResponse, status_code=201)
async def create_lead(
    payload: CreateLeadRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    repo = await _get_repo(request, current_user, session)
    async with _hubspot_api():
        lead = await repo.create(
            name=payload.name,
            email=payload.email,
            company=payload.company,
            source=payload.source,
            notes=payload.notes,
            linkedin_url=payload.linkedin_url,
            phone=payload.phone,
        )
    logging.info("lead %s created by user %s", lead.id, current_user.id)
    return LeadResponse.model_validate(lead)


@router.patch("/leads/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: str,
    update: UpdateLeadRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    repo = await _get_repo(request, current_user, session)
    async with _hubspot_api():
        lead = await repo.update(
            lead_id,
            status=update.status,
            notes_to_append=update.notes_to_append,
        )
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    logging.info("lead %s updated by user %s", lead_id, current_user.id)
    return LeadResponse.model_validate(lead)

from __future__ import annotations

import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.leads import LeadListResponse, LeadResponse, UpdateLeadRequest
from swarm.api.services.workspace import (
    DEFAULT_PAGE_SIZE,
    apply_sort,
    apply_text_search,
    build_owner_map,
    clamp_pagination,
    count_total,
    paginate,
)
from swarm.database.models.lead import Lead, LeadSource, LeadStatus
from swarm.database.models.user import User, UserRole
from swarm.database.scoping import scope_to_owner
from swarm.database.session import get_session

router = APIRouter()

_SORT_FIELDS = {"created_at", "updated_at", "status"}


def _to_response(lead: Lead, owner_map: dict[uuid.UUID, object]) -> LeadResponse:
    response = LeadResponse.model_validate(lead)
    owner = owner_map.get(lead.owner_id)
    if owner is not None:
        response.owner = owner  # type: ignore[assignment]
    return response


@router.get("/leads", response_model=LeadListResponse)
async def list_leads(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    status: Optional[LeadStatus] = None,
    source: Optional[LeadSource] = None,
    q: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1),
    sort: str = "created_at",
    order: str = "desc",
) -> LeadListResponse:
    page, page_size = clamp_pagination(page, page_size)
    stmt = select(Lead)
    stmt = scope_to_owner(stmt, Lead, current_user)
    if status is not None:
        stmt = stmt.where(Lead.status == status)
    if source is not None:
        stmt = stmt.where(Lead.source == source)
    stmt = apply_text_search(stmt, q, [Lead.name, Lead.email, Lead.company, Lead.notes])

    total = await count_total(session, stmt, Lead)
    stmt = apply_sort(stmt, Lead, sort, order, _SORT_FIELDS)
    stmt = paginate(stmt, page, page_size)

    result = await session.execute(stmt)
    leads = list(result.scalars().all())
    owner_map = await build_owner_map(session, [lead.owner_id for lead in leads], current_user)
    items = [_to_response(lead, owner_map) for lead in leads]
    return LeadListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )


@router.get("/leads/{lead_id}", response_model=LeadResponse)
async def get_lead(
    lead_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    result = await session.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalars().first()
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    if current_user.role == UserRole.USER and lead.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Lead not found")
    owner_map = await build_owner_map(session, [lead.owner_id], current_user)
    return _to_response(lead, owner_map)


@router.patch("/leads/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: uuid.UUID,
    update: UpdateLeadRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    result = await session.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalars().first()
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")

    is_admin = current_user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN)
    is_owner = lead.owner_id == current_user.id
    if not is_admin and not is_owner:
        raise HTTPException(status_code=404, detail="Lead not found")

    for key, value in update.model_dump(exclude_unset=True).items():
        setattr(lead, key, value)

    await session.commit()
    await session.refresh(lead)
    logging.info("lead %s updated by user %s", lead_id, current_user.id)
    owner_map = await build_owner_map(session, [lead.owner_id], current_user)
    return _to_response(lead, owner_map)

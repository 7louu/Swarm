import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.drafts import (
    ContentDraftListResponse,
    ContentDraftResponse,
    RejectDraftRequest,
)
from swarm.api.services.workspace import (
    DEFAULT_PAGE_SIZE,
    build_owner_map,
    clamp_pagination,
    count_total,
    paginate,
)
from swarm.database.models.content_draft import ContentDraft, ContentStatus
from swarm.database.models.user import User, UserRole
from swarm.database.scoping import scope_to_owner
from swarm.database.session import get_session

router = APIRouter()


def _to_response(draft: ContentDraft, owner_map: dict[uuid.UUID, object]) -> ContentDraftResponse:
    response = ContentDraftResponse.model_validate(draft)
    owner = owner_map.get(draft.owner_id)
    if owner is not None:
        response.owner = owner  # type: ignore[assignment]
    return response


@router.get("/content/drafts", response_model=ContentDraftListResponse)
async def get_all_content_drafts(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    status: Optional[ContentStatus] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1),
) -> ContentDraftListResponse:
    page, page_size = clamp_pagination(page, page_size)
    stmt = select(ContentDraft)
    stmt = scope_to_owner(stmt, ContentDraft, current_user)
    if status:
        stmt = stmt.where(ContentDraft.status == status)

    total = await count_total(session, stmt, ContentDraft)
    stmt = stmt.order_by(ContentDraft.created_at.desc())
    stmt = paginate(stmt, page, page_size)

    result = await session.execute(stmt)
    drafts = list(result.scalars().all())
    owner_map = await build_owner_map(session, [d.owner_id for d in drafts], current_user)
    items = [_to_response(d, owner_map) for d in drafts]
    return ContentDraftListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )


@router.get("/content/drafts/{draft_id}", response_model=ContentDraftResponse)
async def get_content_draft(
    draft_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ContentDraftResponse:
    result = await session.execute(select(ContentDraft).where(ContentDraft.id == draft_id))
    draft = result.scalars().first()
    if draft is None:
        raise HTTPException(status_code=404, detail="Content draft not found")
    if current_user.role == UserRole.USER and draft.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Content draft not found")
    owner_map = await build_owner_map(session, [draft.owner_id], current_user)
    return _to_response(draft, owner_map)


@router.get("/content/drafts/event/{event_id}", response_model=list[ContentDraftResponse])
async def get_content_drafts_for_event(
    event_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> list[ContentDraftResponse]:
    stmt = select(ContentDraft).where(ContentDraft.event_id == event_id)
    stmt = scope_to_owner(stmt, ContentDraft, current_user)
    result = await session.execute(stmt)
    drafts = list(result.scalars().all())
    if not drafts:
        logging.debug("No content drafts found for event ID: %s", event_id)
        return []
    owner_map = await build_owner_map(session, [d.owner_id for d in drafts], current_user)
    return [_to_response(d, owner_map) for d in drafts]


@router.patch("/content/drafts/{draft_id}/approve", response_model=ContentDraftResponse)
async def approve_content_draft(
    draft_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ContentDraftResponse:
    result = await session.execute(select(ContentDraft).where(ContentDraft.id == draft_id))
    draft = result.scalars().first()
    if not draft:
        logging.warning("Content draft with ID %s not found for approval", draft_id)
        raise HTTPException(status_code=404, detail="Content draft with the specified ID not found")

    if draft.owner_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.PLATFORM_ADMIN):
        raise HTTPException(status_code=403, detail="You do not have permission to moderate this draft.")

    if draft.status != ContentStatus.PENDING:
        logging.warning("Attempt to approve content draft %s not in pending status", draft_id)
        raise HTTPException(
            status_code=400,
            detail="Only content drafts in pending status can be approved",
        )

    draft.status = ContentStatus.APPROVED
    draft.approved_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await session.commit()
    await session.refresh(draft)
    owner_map = await build_owner_map(session, [draft.owner_id], current_user)
    return _to_response(draft, owner_map)


@router.patch("/content/drafts/{draft_id}/reject", response_model=ContentDraftResponse)
async def reject_content_draft(
    draft_id: uuid.UUID,
    request: RejectDraftRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ContentDraftResponse:
    result = await session.execute(select(ContentDraft).where(ContentDraft.id == draft_id))
    draft = result.scalars().first()
    if not draft:
        logging.warning("Content draft with ID %s not found for rejection", draft_id)
        raise HTTPException(status_code=404, detail="Content draft with the specified ID not found")

    if draft.owner_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.PLATFORM_ADMIN):
        raise HTTPException(status_code=403, detail="You do not have permission to moderate this draft.")

    if draft.status != ContentStatus.PENDING:
        logging.warning("Attempt to reject content draft %s not in pending status", draft_id)
        raise HTTPException(
            status_code=400,
            detail="Only content drafts in pending status can be rejected",
        )

    draft.status = ContentStatus.REJECTED
    draft.rejection_reason = request.rejection_reason
    await session.commit()
    await session.refresh(draft)
    owner_map = await build_owner_map(session, [draft.owner_id], current_user)
    return _to_response(draft, owner_map)

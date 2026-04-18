import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user, require_admin
from swarm.api.models.drafts import ContentDraftResponse, RejectDraftRequest
from swarm.database.models.content_draft import ContentDraft, ContentStatus
from swarm.database.models.user import User
from swarm.database.session import get_session

router = APIRouter()


@router.get("/content/drafts")
async def get_all_content_drafts(
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(get_current_user),
    status: Optional[ContentStatus] = None,
) -> list[ContentDraftResponse]:
    query = select(ContentDraft)
    if status:
        query = query.where(ContentDraft.status == status)

    statement = await session.execute(query)
    drafts = statement.scalars().all()
    if not drafts:
        logging.debug(f"No content drafts found with status: {status}")
        return []

    return [ContentDraftResponse.model_validate(draft) for draft in drafts]


@router.get("/content/drafts/{event_id}")
async def get_content_draft(
    event_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(get_current_user),
) -> list[ContentDraftResponse]:
    statement = await session.execute(select(ContentDraft).where(ContentDraft.event_id == event_id))
    drafts = statement.scalars().all()
    if not drafts:
        logging.debug(f"No content drafts found for event ID: {event_id}")
        return []

    return [ContentDraftResponse.model_validate(draft) for draft in drafts]


@router.patch("/content/drafts/{draft_id}/approve")
async def approve_content_draft(
    draft_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> ContentDraftResponse:
    statement = await session.execute(select(ContentDraft).where(ContentDraft.id == draft_id))
    draft = statement.scalars().first()
    if not draft:
        logging.warning(f"Content draft with ID {draft_id} not found for approval")
        raise HTTPException(status_code=404, detail="Content draft with the specified ID not found")

    if draft.status != ContentStatus.PENDING:
        logging.warning(f"Attempt to approve content draft with ID {draft_id} that is not in pending status")
        raise HTTPException(
            status_code=400,
            detail="Only content drafts in pending status can be approved",
        )

    draft.status = ContentStatus.APPROVED
    draft.approved_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await session.commit()
    await session.refresh(draft)

    return ContentDraftResponse.model_validate(draft)


@router.patch("/content/drafts/{draft_id}/reject")
async def reject_content_draft(
    draft_id: uuid.UUID,
    request: RejectDraftRequest,
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> ContentDraftResponse:
    statement = await session.execute(select(ContentDraft).where(ContentDraft.id == draft_id))
    draft = statement.scalars().first()
    if not draft:
        logging.warning(f"Content draft with ID {draft_id} not found for rejection")
        raise HTTPException(status_code=404, detail="Content draft with the specified ID not found")

    if draft.status != ContentStatus.PENDING:
        logging.warning(f"Attempt to reject content draft with ID {draft_id} that is not in pending status")
        raise HTTPException(
            status_code=400,
            detail="Only content drafts in pending status can be rejected",
        )

    draft.status = ContentStatus.REJECTED
    draft.rejection_reason = request.rejection_reason
    await session.commit()
    await session.refresh(draft)

    return ContentDraftResponse.model_validate(draft)

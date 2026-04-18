import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import require_admin
from swarm.api.models.publish import PublishRequest, PublishResponse
from swarm.api.services.linkedin_publishing import LinkedinPublishService
from swarm.database.models.user import User
from swarm.database.session import get_session
from swarm.utils.exceptions import ServiceError

router = APIRouter()


@router.post("/publish/linkedin", status_code=202)
async def publish_to_linkedin(
    publish_request: PublishRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> PublishResponse:
    try:
        linkedin_publish_service = LinkedinPublishService(redis_pool=request.app.state.redis_pool, db_session=session)

        job_id = await linkedin_publish_service.publish(publish_request.draft_id)

        return PublishResponse(job_id=job_id, status="queued", draft_id=publish_request.draft_id)
    except ServiceError as e:
        logging.error(f"Error during LinkedIn publishing: {e.message}")
        raise HTTPException(status_code=e.status_code, detail=e.message)

from fastapi import APIRouter, HTTPException, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from swarm.api.models.content import ContentRequest, ContentResponse
from swarm.api.services.content_generation import ContentGenerationService
from swarm.api.services.dependencies import get_session
from swarm.utils.exceptions import ServiceError
import logging


router = APIRouter()

@router.post("/content/generate", status_code=202)
async def create_content(
    content_request: ContentRequest,
    request: Request,
    session: AsyncSession = Depends(get_session)
) -> ContentResponse:
    try:
        content_generation_service = ContentGenerationService(
            redis_pool=request.app.state.redis_pool,
            db_session=session
        )

        job_id = await content_generation_service.generate(
            content_request.event_id,
            content_request.platform
        )

        return ContentResponse(
            job_id=job_id,
            event_id=content_request.event_id,
            status="queued"
        )
    except ServiceError as e:
        logging.error(f"Service error during content generation: {e.message}")
        raise HTTPException(status_code=e.status_code, detail=e.message)





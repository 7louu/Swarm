from fastapi import APIRouter, HTTPException, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from swarm.api.models.content import ContentRequest, ContentResponse, ContentDraftResponse
from swarm.api.services.dependencies import get_session
from datetime import datetime, UTC
from typing import Optional
import uuid
import logging

router = APIRouter()

@router.post("/content/generate", status_code=202)
async def create_content(content_request: ContentRequest, session: AsyncSession = Depends(get_session)) -> ContentResponse:
    pass

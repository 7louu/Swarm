from fastapi import APIRouter, HTTPException, Depends, Request
from swarm.api.services.dependencies import get_session
from swarm.database.models.linkedin_credential import LinkedinCredential
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert
from datetime import datetime, timedelta, UTC
import jwt
import secrets
import logging

router = APIRouter()

@router.get("/linkedin/auth")
async def get_linkedin_auth_url(request: Request) -> str:
    redis_pool = request.app.state.redis_pool
    state = secrets.token_urlsafe(16)
    await redis_pool.set(f"linkedin_state:{state}", "1", ex=300)
    linkedin_client = request.app.state.linkedin_client

    return linkedin_client.get_auth_url(state)

@router.get("/linkedin/callback")
async def linkedin_callback(code: str, state: str, request: Request, session: AsyncSession = Depends(get_session)) -> dict:
    redis_pool = request.app.state.redis_pool
    stored_state = await redis_pool.get(f"linkedin_state:{state}")

    if not stored_state:
        logging.warning(f"Invalid LinkedIn OAuth state: {state}")
        raise HTTPException(status_code=400, detail="Invalid state parameter")

    await redis_pool.delete(f"linkedin_state:{state}")
    linkedin_client = request.app.state.linkedin_client
    token_response = await linkedin_client.exchange_code_for_token(code)

    if not token_response:
        logging.error("Failed to exchange code for token during LinkedIn OAuth callback")
        raise HTTPException(status_code=400, detail="Failed to exchange code for token")

    decoded_token = jwt.decode(token_response["id_token"], options={"verify_signature": False})
    user_id = decoded_token.get("sub")
    user_name = decoded_token.get("name")

    if not user_id:
        logging.error("Failed to decode user ID from LinkedIn ID token")
        raise HTTPException(status_code=400, detail="Failed to decode user ID from token")

    statement = pg_insert(LinkedinCredential).values(
        access_token=token_response["access_token"],
        refresh_token=token_response.get("refresh_token"),
        token_expires_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(seconds=token_response["expires_in"]),
        linkedin_user_id=user_id,
        linkedin_username=user_name
    ).on_conflict_do_update(
        index_elements=["linkedin_user_id"],
        set_={
            "access_token": token_response["access_token"],
            "refresh_token": token_response.get("refresh_token"),
            "token_expires_at": datetime.now(UTC).replace(tzinfo=None) + timedelta(seconds=token_response["expires_in"]),
            "linkedin_username": user_name
        }
    )
    await session.execute(statement)
    await session.commit()

    return {"message": "LinkedIn account linked successfully.", "linkedin_user_id": user_id, "linkedin_username": user_name}
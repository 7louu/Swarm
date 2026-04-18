import logging
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import require_admin
from swarm.database.models.linkedin_credential import LinkedinCredential
from swarm.database.models.user import User
from swarm.database.session import get_session

router = APIRouter()


@router.get("/linkedin/auth")
async def get_linkedin_auth_url(
    request: Request,
    _current_user: User = Depends(require_admin),
) -> str:
    redis_store = request.app.state.redis_store
    state = secrets.token_urlsafe(16)
    await redis_store.set_auth_state(state, "1", ttl=300)
    linkedin_client = request.app.state.linkedin_client

    return linkedin_client.get_auth_url(state)


@router.get("/linkedin/callback")
async def linkedin_callback(
    code: str,
    state: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict:
    redis_store = request.app.state.redis_store
    stored_state = await redis_store.get_auth_state(state)

    if not stored_state:
        logging.warning("Invalid LinkedIn OAuth state")
        raise HTTPException(status_code=400, detail="Invalid state parameter")

    await redis_store.delete_auth_state(state)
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

    statement = (
        pg_insert(LinkedinCredential)
        .values(
            access_token=token_response["access_token"],
            refresh_token=token_response.get("refresh_token"),
            token_expires_at=datetime.now(timezone.utc).replace(tzinfo=None)
            + timedelta(seconds=token_response["expires_in"]),
            linkedin_user_id=user_id,
            linkedin_username=user_name,
        )
        .on_conflict_do_update(
            index_elements=["linkedin_user_id"],
            set_={
                "access_token": token_response["access_token"],
                "refresh_token": token_response.get("refresh_token"),
                "token_expires_at": datetime.now(timezone.utc).replace(tzinfo=None)
                + timedelta(seconds=token_response["expires_in"]),
                "linkedin_username": user_name,
            },
        )
    )
    await session.execute(statement)
    await session.commit()

    return {
        "message": "LinkedIn account linked successfully.",
        "linkedin_user_id": user_id,
        "linkedin_username": user_name,
    }

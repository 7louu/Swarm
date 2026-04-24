import json
import logging
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.auth.google_oauth import get_google_oauth_config
from swarm.database.models.linkedin_credential import LinkedinCredential
from swarm.database.models.user import User
from swarm.database.session import get_session

router = APIRouter()


LINKEDIN_STATE_TTL_SECONDS = 300
ALLOWED_RETURN_PREFIXES = ("/studio/integrations", "/integrations")
DEFAULT_STUDIO_RETURN = "/studio/integrations"


def _safe_return_path(candidate: str | None, default: str) -> str:
    """Only allow returning the user to known Studio / onboarding paths.

    Prevents an attacker from crafting a return URL that bounces the user to
    an external site after a successful OAuth exchange.
    """
    if not candidate:
        return default
    if any(candidate.startswith(prefix) for prefix in ALLOWED_RETURN_PREFIXES):
        return candidate
    return default


def _resolve_frontend_base() -> str:
    return get_google_oauth_config().frontend_url.rstrip("/")


@router.get("/linkedin/auth")
async def get_linkedin_auth_url(
    request: Request,
    return_to: str | None = None,
    current_user: User = Depends(get_current_user),
) -> dict:
    """Return a LinkedIn authorization URL for the current user to visit.

    The state token is persisted server-side (Redis) keyed to
    `user_id + optional return path`, so the callback recovers both without
    trusting any client-side value.
    """
    redis_store = request.app.state.redis_store
    state = secrets.token_urlsafe(16)
    payload = json.dumps(
        {
            "user_id": str(current_user.id),
            "return_to": _safe_return_path(return_to, DEFAULT_STUDIO_RETURN),
        }
    )
    await redis_store.set_auth_state(state, payload, ttl=LINKEDIN_STATE_TTL_SECONDS)
    linkedin_client = request.app.state.linkedin_client
    return {"auth_url": linkedin_client.get_auth_url(state)}


@router.get("/linkedin/callback")
async def linkedin_callback(
    code: str,
    state: str,
    request: Request,
    format: str | None = None,
    session: AsyncSession = Depends(get_session),
):
    """Handle the LinkedIn OAuth redirect.

    Default response: redirect to the frontend with a success/failure query
    flag. Pass `?format=json` for integration tests that need the raw payload.
    """
    want_json = (format or "").lower() == "json"
    frontend_base = _resolve_frontend_base()

    def _fail(reason: str, status_code: int = 400):
        if want_json:
            raise HTTPException(status_code=status_code, detail=reason)
        return RedirectResponse(
            url=f"{frontend_base}{DEFAULT_STUDIO_RETURN}?error={reason}",
            status_code=302,
        )

    redis_store = request.app.state.redis_store
    raw_state = await redis_store.get_auth_state(state)

    if not raw_state:
        logging.warning("Invalid or expired LinkedIn OAuth state")
        return _fail("invalid_state")

    await redis_store.delete_auth_state(state)

    try:
        state_payload = json.loads(raw_state)
        user_id = state_payload["user_id"]
        return_to = _safe_return_path(state_payload.get("return_to"), DEFAULT_STUDIO_RETURN)
    except (json.JSONDecodeError, KeyError, TypeError):
        logging.error("Malformed LinkedIn OAuth state payload")
        return _fail("invalid_state")

    linkedin_client = request.app.state.linkedin_client
    token_response = await linkedin_client.exchange_code_for_token(code)

    if not token_response:
        logging.error("Failed to exchange code for token during LinkedIn OAuth callback")
        return _fail("token_exchange_failed")

    decoded_token = jwt.decode(token_response["id_token"], options={"verify_signature": False})
    linkedin_user_id = decoded_token.get("sub")
    linkedin_username = decoded_token.get("name")

    if not linkedin_user_id:
        logging.error("Failed to decode user ID from LinkedIn ID token")
        return _fail("missing_linkedin_user_id")

    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=token_response["expires_in"])
    statement = (
        pg_insert(LinkedinCredential)
        .values(
            user_id=user_id,
            access_token=token_response["access_token"],
            refresh_token=token_response.get("refresh_token"),
            token_expires_at=expires_at,
            linkedin_user_id=linkedin_user_id,
            linkedin_username=linkedin_username,
            is_active=True,
        )
        .on_conflict_do_update(
            constraint="uq_linkedin_credential_user_linkedin_user",
            set_={
                "access_token": token_response["access_token"],
                "refresh_token": token_response.get("refresh_token"),
                "token_expires_at": expires_at,
                "linkedin_username": linkedin_username,
                "is_active": True,
            },
        )
    )
    await session.execute(statement)
    await session.commit()

    if want_json:
        return JSONResponse(
            {
                "message": "LinkedIn account linked successfully.",
                "linkedin_user_id": linkedin_user_id,
                "linkedin_username": linkedin_username,
            }
        )

    separator = "&" if "?" in return_to else "?"
    redirect_url = f"{frontend_base}{return_to}{separator}connected=linkedin"
    return RedirectResponse(url=redirect_url, status_code=302)

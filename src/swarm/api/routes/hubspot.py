import json
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.auth.google_oauth import get_google_oauth_config
from swarm.database.models.hubspot_credential import HubspotCredential
from swarm.database.models.user import User
from swarm.database.session import get_session

router = APIRouter()


HUBSPOT_STATE_TTL_SECONDS = 300
ALLOWED_RETURN_PREFIXES = ("/studio/integrations", "/integrations")
DEFAULT_STUDIO_RETURN = "/studio/integrations"


def _safe_return_path(candidate: str | None, default: str) -> str:
    if not candidate:
        return default
    if any(candidate.startswith(prefix) for prefix in ALLOWED_RETURN_PREFIXES):
        return candidate
    return default


def _resolve_frontend_base() -> str:
    return get_google_oauth_config().frontend_url.rstrip("/")


@router.get("/hubspot/auth")
async def get_hubspot_auth_url(
    request: Request,
    return_to: str | None = None,
    current_user: User = Depends(get_current_user),
) -> dict:
    redis_store = request.app.state.redis_store
    state = secrets.token_urlsafe(16)
    payload = json.dumps(
        {
            "user_id": str(current_user.id),
            "return_to": _safe_return_path(return_to, DEFAULT_STUDIO_RETURN),
        }
    )
    await redis_store.set_auth_state(state, payload, ttl=HUBSPOT_STATE_TTL_SECONDS)
    hubspot_client = request.app.state.hubspot_client
    return {"auth_url": hubspot_client.get_auth_url(state)}


@router.get("/hubspot/callback")
async def hubspot_callback(
    code: str,
    state: str,
    request: Request,
    format: str | None = None,
    session: AsyncSession = Depends(get_session),
):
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
        logging.warning("Invalid or expired HubSpot OAuth state")
        return _fail("invalid_state")

    await redis_store.delete_auth_state(state)

    try:
        state_payload = json.loads(raw_state)
        user_id = state_payload["user_id"]
        return_to = _safe_return_path(state_payload.get("return_to"), DEFAULT_STUDIO_RETURN)
    except (json.JSONDecodeError, KeyError, TypeError):
        logging.error("Malformed HubSpot OAuth state payload")
        return _fail("invalid_state")

    hubspot_client = request.app.state.hubspot_client
    token_response = await hubspot_client.exchange_code_for_token(code)

    if not token_response:
        logging.error("Failed to exchange code for token during HubSpot OAuth callback")
        return _fail("token_exchange_failed")

    # HubSpot's token response does not embed an id_token; fetch hub_id via
    # the introspection endpoint so we can store it for display + uniqueness.
    token_info = await hubspot_client.get_token_info(token_response["access_token"])
    if not token_info or "hub_id" not in token_info:
        logging.error("Failed to fetch HubSpot token info during OAuth callback")
        return _fail("missing_hub_info")

    hub_id = str(token_info["hub_id"])
    hub_domain = token_info.get("hub_domain")

    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=token_response["expires_in"])
    statement = (
        pg_insert(HubspotCredential)
        .values(
            user_id=user_id,
            access_token=token_response["access_token"],
            refresh_token=token_response.get("refresh_token"),
            token_expires_at=expires_at,
            hub_id=hub_id,
            hub_domain=hub_domain,
            is_active=True,
        )
        .on_conflict_do_update(
            constraint="uq_hubspot_credential_user_hub",
            set_={
                "access_token": token_response["access_token"],
                "refresh_token": token_response.get("refresh_token"),
                "token_expires_at": expires_at,
                "hub_domain": hub_domain,
                "is_active": True,
            },
        )
    )
    await session.execute(statement)
    await session.commit()

    if want_json:
        return JSONResponse(
            {
                "message": "HubSpot account linked successfully.",
                "hub_id": hub_id,
                "hub_domain": hub_domain,
            }
        )

    separator = "&" if "?" in return_to else "?"
    redirect_url = f"{frontend_base}{return_to}{separator}connected=hubspot"
    return RedirectResponse(url=redirect_url, status_code=302)

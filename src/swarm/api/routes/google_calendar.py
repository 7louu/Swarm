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
from swarm.database.models.google_calendar_credential import GoogleCalendarCredential
from swarm.database.models.user import User
from swarm.database.session import get_session

router = APIRouter()

GOOGLE_CALENDAR_STATE_TTL_SECONDS = 300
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


@router.get("/google-calendar/auth")
async def get_google_calendar_auth_url(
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
    await redis_store.set_auth_state(state, payload, ttl=GOOGLE_CALENDAR_STATE_TTL_SECONDS)
    google_calendar_client = request.app.state.google_calendar_client
    return {"auth_url": google_calendar_client.get_auth_url(state)}


@router.get("/google-calendar/callback")
async def google_calendar_callback(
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
        logging.warning("Invalid or expired Google Calendar OAuth state")
        return _fail("invalid_state")

    await redis_store.delete_auth_state(state)

    try:
        state_payload = json.loads(raw_state)
        user_id = state_payload["user_id"]
        return_to = _safe_return_path(state_payload.get("return_to"), DEFAULT_STUDIO_RETURN)
    except (json.JSONDecodeError, KeyError, TypeError):
        logging.error("Malformed Google Calendar OAuth state payload")
        return _fail("invalid_state")

    google_calendar_client = request.app.state.google_calendar_client
    token_response = await google_calendar_client.exchange_code_for_token(code)

    if not token_response:
        logging.error("Failed to exchange code for token during Google Calendar OAuth callback")
        return _fail("token_exchange_failed")

    id_token = token_response.get("id_token")
    if not id_token:
        logging.error("Google Calendar token response missing id_token")
        return _fail("missing_id_token")

    decoded_token = jwt.decode(id_token, options={"verify_signature": False})
    google_account_id = decoded_token.get("sub")
    google_email = decoded_token.get("email", "")

    if not google_account_id:
        logging.error("Failed to decode account ID from Google Calendar id_token")
        return _fail("missing_account_id")

    expires_in = token_response.get("expires_in", 3600)
    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(seconds=expires_in)

    statement = (
        pg_insert(GoogleCalendarCredential)
        .values(
            user_id=user_id,
            access_token=token_response["access_token"],
            refresh_token=token_response.get("refresh_token"),
            token_expires_at=expires_at,
            google_account_id=google_account_id,
            google_email=google_email,
            is_active=True,
        )
        .on_conflict_do_update(
            constraint="uq_google_calendar_credential_user_account",
            set_={
                "access_token": token_response["access_token"],
                "refresh_token": token_response.get("refresh_token"),
                "token_expires_at": expires_at,
                "google_email": google_email,
                "is_active": True,
            },
        )
    )
    await session.execute(statement)
    await session.commit()

    if want_json:
        return JSONResponse(
            {
                "message": "Google Calendar linked successfully.",
                "google_account_id": google_account_id,
                "google_email": google_email,
            }
        )

    separator = "&" if "?" in return_to else "?"
    redirect_url = f"{frontend_base}{return_to}{separator}connected=google_calendar"
    return RedirectResponse(url=redirect_url, status_code=302)

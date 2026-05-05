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
from swarm.database.models.jira_credential import JiraCredential
from swarm.database.models.user import User
from swarm.database.session import get_session

router = APIRouter()


ATLASSIAN_STATE_TTL_SECONDS = 300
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


def _normalize_sites(raw_sites: list[dict] | None) -> list[dict]:
    if not raw_sites:
        return []
    out: list[dict] = []
    for entry in raw_sites:
        if not isinstance(entry, dict):
            continue
        cloud_id = entry.get("id")
        if not cloud_id:
            continue
        avatar = entry.get("avatarUrl")
        out.append(
            {
                "cloud_id": str(cloud_id),
                "url": entry.get("url"),
                "name": entry.get("name"),
                "scopes": list(entry.get("scopes") or []),
                "avatar_url": avatar,
            }
        )
    return out


@router.get("/atlassian/auth")
async def get_atlassian_auth_url(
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
    await redis_store.set_auth_state(state, payload, ttl=ATLASSIAN_STATE_TTL_SECONDS)
    atlassian_client = request.app.state.atlassian_client
    if atlassian_client is None:
        raise HTTPException(status_code=503, detail="atlassian_unavailable")
    return {"auth_url": atlassian_client.get_auth_url(state)}


@router.get("/atlassian/callback")
async def atlassian_callback(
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
        logging.warning("Invalid or expired Atlassian OAuth state")
        return _fail("invalid_state")

    await redis_store.delete_auth_state(state)

    try:
        state_payload = json.loads(raw_state)
        user_id = state_payload["user_id"]
        return_to = _safe_return_path(state_payload.get("return_to"), DEFAULT_STUDIO_RETURN)
    except (json.JSONDecodeError, KeyError, TypeError):
        logging.error("Malformed Atlassian OAuth state payload")
        return _fail("invalid_state")

    atlassian_client = request.app.state.atlassian_client
    if atlassian_client is None:
        return _fail("atlassian_unavailable", status_code=503)

    token_response = await atlassian_client.exchange_code_for_token(code)
    if not token_response or "access_token" not in token_response:
        logging.error("Failed to exchange code for token during Atlassian OAuth callback")
        return _fail("token_exchange_failed")

    sites_raw = await atlassian_client.get_accessible_resources(token_response["access_token"])
    accessible_sites = _normalize_sites(sites_raw)
    if not accessible_sites:
        logging.error(
            "Atlassian OAuth token granted but no accessible sites were returned",
        )
        return _fail("no_accessible_sites")

    expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(
        seconds=token_response.get("expires_in", 3600)
    )
    statement = (
        pg_insert(JiraCredential)
        .values(
            user_id=user_id,
            access_token=token_response["access_token"],
            refresh_token=token_response.get("refresh_token"),
            token_expires_at=expires_at,
            accessible_sites=accessible_sites,
            is_active=True,
        )
        .on_conflict_do_update(
            constraint="uq_jira_credential_user",
            set_={
                "access_token": token_response["access_token"],
                "refresh_token": token_response.get("refresh_token"),
                "token_expires_at": expires_at,
                "accessible_sites": accessible_sites,
                "is_active": True,
            },
        )
    )
    await session.execute(statement)
    await session.commit()

    if want_json:
        return JSONResponse(
            {
                "message": "Atlassian account linked successfully.",
                "sites": accessible_sites,
            }
        )

    separator = "&" if "?" in return_to else "?"
    redirect_url = f"{frontend_base}{return_to}{separator}connected=atlassian"
    return RedirectResponse(url=redirect_url, status_code=302)

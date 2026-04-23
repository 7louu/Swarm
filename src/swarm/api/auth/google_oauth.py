"""Google OAuth 2.0 helpers for /api/auth/google/login and /callback."""

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Optional
from urllib.parse import urlencode

import httpx
import jwt
from fastapi import HTTPException, status
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from swarm.api.auth.config import get_auth_config

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
GOOGLE_SCOPES = "openid email profile"
OAUTH_STATE_COOKIE = "swarm_oauth_state"
OAUTH_STATE_TTL_MINUTES = 10


class GoogleOAuthConfig(BaseSettings):
    client_id: str = Field(validation_alias="SWARM_GOOGLE_CLIENT_ID")
    client_secret: str = Field(validation_alias="SWARM_GOOGLE_CLIENT_SECRET")
    redirect_uri: str = Field(validation_alias="SWARM_GOOGLE_REDIRECT_URI")
    frontend_url: str = Field(validation_alias="SWARM_FRONTEND_URL")

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
    )


@lru_cache()
def get_google_oauth_config() -> GoogleOAuthConfig:
    return GoogleOAuthConfig()


def is_google_oauth_configured() -> bool:
    """Return True when all required Google OAuth env vars are set."""
    try:
        get_google_oauth_config()
        return True
    except Exception:
        return False


def create_oauth_state_token() -> str:
    """Create a short-lived signed state token for CSRF protection."""
    auth_config = get_auth_config()
    payload = {
        "purpose": "google_oauth_state",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=OAUTH_STATE_TTL_MINUTES),
    }
    return jwt.encode(payload, auth_config.jwt_secret_key, algorithm=auth_config.jwt_algorithm)


def verify_oauth_state_token(token: str) -> None:
    """Raise 400 if the state token is missing, expired, or has the wrong purpose."""
    auth_config = get_auth_config()
    try:
        payload = jwt.decode(token, auth_config.jwt_secret_key, algorithms=[auth_config.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OAuth state",
        ) from exc
    if payload.get("purpose") != "google_oauth_state":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OAuth state",
        )


def build_authorize_url(state: str, config: Optional[GoogleOAuthConfig] = None) -> str:
    """Construct the Google authorize URL the user is redirected to."""
    cfg = config or get_google_oauth_config()
    params = {
        "client_id": cfg.client_id,
        "redirect_uri": cfg.redirect_uri,
        "response_type": "code",
        "scope": GOOGLE_SCOPES,
        "state": state,
        "access_type": "online",
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTHORIZE_URL}?{urlencode(params)}"


async def exchange_code_for_userinfo(code: str, config: Optional[GoogleOAuthConfig] = None) -> dict:
    """Exchange an OAuth code for Google userinfo. Returns a dict with email, sub, name, picture.

    Raises HTTPException(502) if Google responds with an error, or the email claim
    is missing, or email_verified is not true.
    """
    cfg = config or get_google_oauth_config()
    async with httpx.AsyncClient(timeout=10.0) as client:
        token_response = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": cfg.client_id,
                "client_secret": cfg.client_secret,
                "redirect_uri": cfg.redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if token_response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to exchange authorization code with Google",
            )
        access_token = token_response.json().get("access_token")
        if not access_token:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Google token response missing access_token",
            )

        userinfo_response = await client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if userinfo_response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to fetch Google userinfo",
            )
        userinfo = userinfo_response.json()

    if not userinfo.get("email"):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Google userinfo missing email",
        )
    if userinfo.get("email_verified") is False:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Google email is not verified",
        )
    return userinfo

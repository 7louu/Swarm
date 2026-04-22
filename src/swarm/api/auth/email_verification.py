"""Email verification token helpers (signed JWTs, 24h TTL)."""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, status

from swarm.api.auth.config import get_auth_config

EMAIL_VERIFICATION_PURPOSE = "email_verification"
EMAIL_VERIFICATION_TTL_HOURS = 24


def create_email_verification_token(user_id: uuid.UUID) -> str:
    auth_config = get_auth_config()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "purpose": EMAIL_VERIFICATION_PURPOSE,
        "iat": now,
        "exp": now + timedelta(hours=EMAIL_VERIFICATION_TTL_HOURS),
    }
    return jwt.encode(payload, auth_config.jwt_secret_key, algorithm=auth_config.jwt_algorithm)


def decode_email_verification_token(token: str) -> uuid.UUID:
    """Return the user_id encoded in the token. Raises 400 on invalid/expired/wrong-purpose tokens."""
    auth_config = get_auth_config()
    try:
        payload = jwt.decode(token, auth_config.jwt_secret_key, algorithms=[auth_config.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification link has expired",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification link",
        ) from exc

    if payload.get("purpose") != EMAIL_VERIFICATION_PURPOSE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification link",
        )

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification link",
        )
    try:
        return uuid.UUID(sub)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification link",
        ) from exc

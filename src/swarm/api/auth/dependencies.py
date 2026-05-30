import logging

from fastapi import Depends, HTTPException, Request, WebSocket, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.config import get_auth_config
from swarm.api.auth.security import decode_access_token
from swarm.database.models.user import User, UserRole
from swarm.database.session import get_session

LOGIN_RATE_LIMIT = 5
LOGIN_RATE_WINDOW = 60
RESEND_VERIFICATION_RATE_LIMIT = 3
RESEND_VERIFICATION_RATE_WINDOW = 600
SIGNUP_RATE_LIMIT = 5
SIGNUP_RATE_WINDOW = 3600

# auto_error=False so missing Authorization header does not raise; we fall back to cookie.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def _extract_token(request: Request, bearer_token: str | None) -> str:
    """Return the JWT from the session cookie if present, else from the Bearer header."""
    cookie_name = get_auth_config().cookie_name
    cookie_token = request.cookies.get(cookie_name)
    token = cookie_token or bearer_token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token


async def get_current_user(
    request: Request,
    bearer_token: str | None = Depends(oauth2_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    token = _extract_token(request, bearer_token)
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    statement = await session.execute(select(User).where(User.id == user_id))
    user = statement.scalars().first()

    if not user:
        logging.warning("Token references non-existent user: %s", user_id)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        logging.warning("Deactivated user attempted access: %s", user_id)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    return user


async def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role not in (UserRole.ADMIN, UserRole.PLATFORM_ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return user


async def require_platform_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != UserRole.PLATFORM_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return user


async def rate_limit_login(request: Request) -> None:
    redis_store = getattr(request.app.state, "redis_store", None)
    if redis_store is None:
        return

    client_ip = request.client.host if request.client else "unknown"
    key = redis_store._key("rate_limit", "login", client_ip)

    current = await redis_store._conn.incr(key)
    if current == 1:
        await redis_store._conn.expire(key, LOGIN_RATE_WINDOW)

    if current > LOGIN_RATE_LIMIT:
        ttl = await redis_store._conn.ttl(key)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
            headers={"Retry-After": str(max(ttl, 1))},
        )


async def rate_limit_resend_verification(request: Request) -> None:
    """Per-IP rate limit for the resend-verification endpoint."""
    redis_store = getattr(request.app.state, "redis_store", None)
    if redis_store is None:
        return

    client_ip = request.client.host if request.client else "unknown"
    key = redis_store._key("rate_limit", "resend_verification", client_ip)

    current = await redis_store._conn.incr(key)
    if current == 1:
        await redis_store._conn.expire(key, RESEND_VERIFICATION_RATE_WINDOW)

    if current > RESEND_VERIFICATION_RATE_LIMIT:
        ttl = await redis_store._conn.ttl(key)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many verification requests. Try again later.",
            headers={"Retry-After": str(max(ttl, 1))},
        )


async def rate_limit_signup(request: Request) -> None:
    """Per-IP rate limit for the public signup endpoint."""
    redis_store = getattr(request.app.state, "redis_store", None)
    if redis_store is None:
        return

    client_ip = request.client.host if request.client else "unknown"
    key = redis_store._key("rate_limit", "signup", client_ip)

    current = await redis_store._conn.incr(key)
    if current == 1:
        await redis_store._conn.expire(key, SIGNUP_RATE_WINDOW)

    if current > SIGNUP_RATE_LIMIT:
        ttl = await redis_store._conn.ttl(key)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many signup attempts. Try again later.",
            headers={"Retry-After": str(max(ttl, 1))},
        )


# WebSocket close code 1008 is "policy violation" — used for auth failures.
WS_POLICY_VIOLATION = 1008


class WsAuthError(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


async def get_current_user_ws(websocket: WebSocket, session: AsyncSession) -> User:
    cookie_name = get_auth_config().cookie_name
    token = websocket.cookies.get(cookie_name)
    if not token:
        raise WsAuthError("Not authenticated")

    try:
        payload = decode_access_token(token)
    except Exception as exc:
        raise WsAuthError(f"Invalid token: {exc}") from exc

    user_id = payload.get("sub")
    if not user_id:
        raise WsAuthError("Invalid token payload")

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if user is None:
        logging.warning("WS token references non-existent user: %s", user_id)
        raise WsAuthError("User not found")
    if not user.is_active:
        logging.warning("WS deactivated user attempted access: %s", user_id)
        raise WsAuthError("Account is deactivated")

    return user

import logging

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.security import decode_access_token
from swarm.database.models.user import User, UserRole
from swarm.database.session import get_session

LOGIN_RATE_LIMIT = 5
LOGIN_RATE_WINDOW = 60

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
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
    if user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return user


async def require_super_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != UserRole.SUPER_ADMIN:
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

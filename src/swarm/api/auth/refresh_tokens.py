import logging
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.security import (
    generate_refresh_token,
    hash_refresh_token,
    refresh_token_expiry,
)
from swarm.database.models.refresh_token import RefreshToken


async def issue_refresh_token(
    session: AsyncSession,
    user_id: UUID,
    *,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
    replaces: Optional[RefreshToken] = None,
) -> tuple[str, RefreshToken]:
    raw = generate_refresh_token()
    row = RefreshToken(
        user_id=user_id,
        token_hash=hash_refresh_token(raw),
        expires_at=refresh_token_expiry(),
        user_agent=user_agent,
        ip_address=ip_address,
    )
    session.add(row)
    await session.flush()  # populate row.id

    if replaces is not None:
        replaces.revoked_at = datetime.now(timezone.utc).replace(tzinfo=None)
        replaces.replaced_by_id = row.id
        session.add(replaces)

    return raw, row


async def find_refresh_token(session: AsyncSession, raw_token: str) -> Optional[RefreshToken]:
    token_hash = hash_refresh_token(raw_token)
    result = await session.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    return result.scalars().first()


async def revoke_refresh_token(session: AsyncSession, raw_token: str) -> None:
    row = await find_refresh_token(session, raw_token)
    if row is not None and row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc).replace(tzinfo=None)
        session.add(row)


async def revoke_all_for_user(session: AsyncSession, user_id: UUID) -> None:
    result = await session.execute(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    rows = result.scalars().all()
    for row in rows:
        row.revoked_at = now
        session.add(row)
    if rows:
        logging.warning(
            "RefreshToken: revoked %d tokens for user %s (suspected reuse)",
            len(rows),
            user_id,
        )

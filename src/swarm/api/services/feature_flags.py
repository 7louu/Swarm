"""Feature flag service.

Simplified v1: platform-wide on/off toggles backed by the `feature_flag` table,
with a short in-process TTL cache to avoid hitting the DB on every router call.
"""

from __future__ import annotations

import logging
import time
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from swarm.database.models.feature_flag import FeatureFlag

logger = logging.getLogger(__name__)

AGENT_FLAG_KEYS: tuple[str, ...] = (
    "agent_tech_support",
    "agent_sales",
    "agent_project_manager",
    "agent_marketing",
)

CLASSIFICATION_TO_FLAG: dict[str, str] = {
    "tech_support": "agent_tech_support",
    "sales": "agent_sales",
    "project_management": "agent_project_manager",
    "marketing": "agent_marketing",
}

DEFAULT_CACHE_TTL_SECONDS = 30.0


class FeatureFlagService:
    """DB-backed feature flag service with a short in-process TTL cache."""

    def __init__(
        self,
        session_factory: async_sessionmaker,
        cache_ttl_seconds: float = DEFAULT_CACHE_TTL_SECONDS,
    ) -> None:
        self._session_factory = session_factory
        self._cache_ttl = cache_ttl_seconds
        self._cache: Optional[dict[str, bool]] = None
        self._cache_expires_at: float = 0.0

    async def _load(self) -> dict[str, bool]:
        async with self._session_factory() as session:
            result = await session.execute(select(FeatureFlag))
            flags = result.scalars().all()
        return {flag.key: flag.enabled for flag in flags}

    async def get_all(self, force_refresh: bool = False) -> dict[str, bool]:
        now = time.monotonic()
        if not force_refresh and self._cache is not None and now < self._cache_expires_at:
            return dict(self._cache)

        flags = await self._load()
        self._cache = flags
        self._cache_expires_at = now + self._cache_ttl
        return dict(flags)

    async def is_enabled(self, key: str, default: bool = True) -> bool:
        flags = await self.get_all()
        return flags.get(key, default)

    async def set_enabled(self, key: str, enabled: bool) -> FeatureFlag:
        async with self._session_factory() as session:
            result = await session.execute(select(FeatureFlag).where(FeatureFlag.key == key))
            flag = result.scalar_one_or_none()
            if flag is None:
                raise KeyError(key)
            flag.enabled = enabled
            session.add(flag)
            await session.commit()
            await session.refresh(flag)

        self.invalidate_cache()
        logger.info("Feature flag updated: key=%s enabled=%s", key, enabled)
        return flag

    def invalidate_cache(self) -> None:
        self._cache = None
        self._cache_expires_at = 0.0

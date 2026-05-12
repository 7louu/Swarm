from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from swarm.api.services.feature_flags import (
    AGENT_FLAG_KEYS,
    CLASSIFICATION_TO_FLAG,
    FeatureFlagService,
)
from swarm.database.models.feature_flag import FeatureFlag


def _flag(key: str, enabled: bool) -> FeatureFlag:
    return FeatureFlag(key=key, enabled=enabled, created_at=datetime.utcnow(), updated_at=datetime.utcnow())


def _session_factory(flags: list[FeatureFlag]):
    session = AsyncMock()
    result = MagicMock()
    result.scalars.return_value.all.return_value = flags
    result.scalar_one_or_none.return_value = flags[0] if flags else None
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()
    session.refresh = AsyncMock()

    class _Ctx:
        async def __aenter__(self_inner):
            return session

        async def __aexit__(self_inner, *_a):
            return False

    return MagicMock(return_value=_Ctx()), session


@pytest.mark.unit
def test_agent_flag_keys_match_classification_mapping():
    assert set(CLASSIFICATION_TO_FLAG.values()).issubset(set(AGENT_FLAG_KEYS))


@pytest.mark.unit
async def test_is_enabled_returns_default_when_key_missing():
    factory, _ = _session_factory([_flag("agent_sales", True)])
    service = FeatureFlagService(factory)
    assert await service.is_enabled("agent_marketing", default=False) is False
    assert await service.is_enabled("agent_sales") is True


@pytest.mark.unit
async def test_set_enabled_raises_key_error_when_flag_missing():
    factory, _ = _session_factory([])
    service = FeatureFlagService(factory)
    with pytest.raises(KeyError):
        await service.set_enabled("agent_sales", True)


@pytest.mark.unit
async def test_cache_invalidation_forces_db_reread():
    factory, session = _session_factory([_flag("agent_sales", True)])
    service = FeatureFlagService(factory)
    await service.get_all()
    await service.get_all()
    assert session.execute.await_count == 1
    service.invalidate_cache()
    await service.get_all()
    assert session.execute.await_count == 2

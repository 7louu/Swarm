"""Unit tests for record_audit."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from swarm.api.services.audit import record_audit
from swarm.database.models.user import User, UserRole


def _fake_session() -> AsyncMock:
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    return session


def _fake_actor() -> User:
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.role = UserRole.ADMIN
    return user


class TestRecordAudit:
    @pytest.mark.asyncio
    async def test_writes_row_with_actor_and_metadata(self):
        session = _fake_session()
        actor = _fake_actor()
        entity_id = uuid4()

        row = await record_audit(
            session,
            actor=actor,
            action="user.role_change",
            entity_type="user",
            entity_id=entity_id,
            metadata={"from": "user", "to": "admin"},
        )

        assert row is not None
        assert row.actor_id == actor.id
        assert row.action == "user.role_change"
        assert row.entity_type == "user"
        assert row.entity_id == entity_id
        assert row.audit_metadata == {"from": "user", "to": "admin"}
        session.add.assert_called_once_with(row)
        session.flush.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_system_event_accepts_none_actor(self):
        session = _fake_session()

        row = await record_audit(session, actor=None, action="system.boot")

        assert row is not None
        assert row.actor_id is None
        assert row.audit_metadata == {}

    @pytest.mark.asyncio
    async def test_flush_failure_returns_none_and_swallows(self):
        session = _fake_session()
        session.flush = AsyncMock(side_effect=RuntimeError("db down"))

        row = await record_audit(
            session,
            actor=_fake_actor(),
            action="user.deactivate",
            entity_type="user",
            entity_id=uuid4(),
        )

        assert row is None

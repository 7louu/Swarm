"""Unit tests for ConversationService message_log instrumentation."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from swarm.api.services.conversation import ConversationService


class _FakeSessionCtx:
    def __init__(self, session):
        self._session = session

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *args):
        return False


def _make_service() -> tuple[ConversationService, MagicMock]:
    db_session = MagicMock()
    db_session.add = MagicMock()
    db_session.commit = AsyncMock()

    tool_registry = MagicMock()
    tool_registry.session_factory = lambda: _FakeSessionCtx(db_session)

    service = ConversationService(
        redis_store=MagicMock(),
        agent_graph=MagicMock(),
        context_builder=MagicMock(),
        router_llm=MagicMock(),
        tool_registry=tool_registry,
        prompt_manager=MagicMock(),
    )
    return service, db_session


class TestMessageLogWrite:
    @pytest.mark.asyncio
    async def test_writes_two_rows_one_user_one_assistant(self):
        service, db_session = _make_service()
        user_id = uuid4()

        await service._write_message_logs(
            session_id="sess-1",
            user_id=user_id,
            agent="tech_support",
            user_message_length=42,
            assistant_message_length=120,
            latency_ms=987,
        )

        assert db_session.add.call_count == 2
        user_row, assistant_row = (c.args[0] for c in db_session.add.call_args_list)

        assert user_row.role == "user"
        assert user_row.session_id == "sess-1"
        assert user_row.user_id == user_id
        assert user_row.agent == "tech_support"
        assert user_row.content_length == 42
        assert user_row.latency_ms is None

        assert assistant_row.role == "assistant"
        assert assistant_row.content_length == 120
        assert assistant_row.latency_ms == 987

        db_session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_swallows_db_errors(self):
        service, db_session = _make_service()
        db_session.commit = AsyncMock(side_effect=RuntimeError("db gone"))

        # Must not raise.
        await service._write_message_logs(
            session_id="sess-2",
            user_id=None,
            agent="router",
            user_message_length=1,
            assistant_message_length=2,
            latency_ms=10,
        )

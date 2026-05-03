"""Tests for `ConversationService.stream_web_message` in supervisor mode.

Covers the PR 4 streaming event contract: ack, supervisor_decision,
agent_started, agent_message, final, done, and the error path.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage

from swarm.agents.errors import AgentExecutionError
from swarm.api.services.conversation import ConversationService


def _async_iter(items):
    """Return a zero-arg callable that yields ``items`` as an async iterator.

    LangGraph's ``astream`` is invoked as ``self.agent_graph.astream(state, ...)``
    and is expected to return an async iterator (NOT a coroutine that resolves
    to one). Using a plain function keeps the call shape correct.
    """

    async def _gen(*_args, **_kwargs):
        for it in items:
            yield it

    return _gen


@pytest.fixture
def redis_store():
    store = AsyncMock()
    store.get_messages.return_value = []
    store.get_current_agent.return_value = None
    store.add_message = AsyncMock()
    store.set_current_agent = AsyncMock()
    return store


def _make_service(redis_store, astream_items_or_exc):
    graph = MagicMock()
    if isinstance(astream_items_or_exc, BaseException):

        async def _raiser(*_args, **_kwargs):
            raise astream_items_or_exc
            yield  # pragma: no cover (make this an async generator)

        graph.astream = _raiser
    else:
        graph.astream = _async_iter(astream_items_or_exc)
    return ConversationService(
        redis_store=redis_store,
        agent_graph=graph,
        context_builder=MagicMock(),
        supervisor_llm=MagicMock(),
        tool_registry=MagicMock(),
    )


async def _collect(stream):
    return [evt async for evt in stream]


class TestSupervisorStream:
    @pytest.mark.asyncio
    async def test_trivial_single_agent_turn(self, redis_store):
        chunks = [
            {
                "supervisor": {
                    "next_agent": "sales",
                    "handoff_context": {"from_agent": "router", "reason": "intent_sales"},
                    "agent_trail": [{"agent": "sales", "reason": "intent_sales"}],
                    "hop_count": 1,
                    "current_agent": "supervisor",
                }
            },
            {
                "sales": {
                    "messages": [AIMessage(content="Sure, here's our pricing.")],
                    "current_agent": "sales",
                    "handoff_context": {"reason": "specialist_done"},
                    "next_agent": None,
                }
            },
        ]
        service = _make_service(redis_store, chunks)
        events = await _collect(service.stream_web_message("web:t1", "How much?"))
        names = [e["event"] for e in events]

        assert names == [
            "ack",
            "supervisor_decision",
            "agent_started",
            "agent_message",
            "final",
            "done",
        ]
        decision = events[1]["data"]
        assert decision["to_agent"] == "sales"
        assert decision["reason"] == "intent_sales"
        assert events[2]["data"] == {"agent": "sales"}
        assert events[3]["data"]["agent"] == "sales"
        assert events[3]["data"]["content"] == "Sure, here's our pricing."
        final = events[4]["data"]
        assert final["agent"] == "sales"
        assert final["content"] == "Sure, here's our pricing."
        assert len(final["trail"]) == 1
        done = events[5]["data"]
        assert done["final_agent"] == "sales"
        assert done["transfer_occurred"] is False
        redis_store.set_current_agent.assert_awaited_with("web:t1", "sales")

    @pytest.mark.asyncio
    async def test_collab_two_specialists(self, redis_store):
        chunks = [
            {
                "supervisor": {
                    "next_agent": "sales",
                    "handoff_context": {"from_agent": "router", "reason": "intent_sales"},
                    "agent_trail": [{"agent": "sales", "reason": "intent_sales"}],
                    "hop_count": 1,
                    "current_agent": "supervisor",
                }
            },
            {
                "sales": {
                    "messages": [AIMessage(content="Pricing details.")],
                    "current_agent": "sales",
                    "handoff_context": {"reason": "needs_pm"},
                    "next_agent": None,
                }
            },
            {
                "supervisor": {
                    "next_agent": "project_manager",
                    "handoff_context": {"from_agent": "sales", "reason": "needs_pm"},
                    "agent_trail": [{"agent": "project_manager", "reason": "needs_pm"}],
                    "hop_count": 2,
                    "current_agent": "supervisor",
                }
            },
            {
                "project_manager": {
                    "messages": [AIMessage(content="Timeline is 2 weeks.")],
                    "current_agent": "project_manager",
                    "handoff_context": {"reason": "specialist_done"},
                    "next_agent": None,
                }
            },
        ]
        service = _make_service(redis_store, chunks)
        events = await _collect(service.stream_web_message("web:t2", "Pricing & timeline?"))

        decisions = [e for e in events if e["event"] == "supervisor_decision"]
        starts = [e for e in events if e["event"] == "agent_started"]
        msgs = [e for e in events if e["event"] == "agent_message"]
        finals = [e for e in events if e["event"] == "final"]

        assert len(decisions) == 2
        assert [d["data"]["to_agent"] for d in decisions] == ["sales", "project_manager"]
        assert [s["data"]["agent"] for s in starts] == ["sales", "project_manager"]
        assert [m["data"]["content"] for m in msgs] == ["Pricing details.", "Timeline is 2 weeks."]
        assert len(finals) == 1
        assert finals[0]["data"]["agent"] == "project_manager"
        assert finals[0]["data"]["content"] == "Timeline is 2 weeks."
        assert len(finals[0]["data"]["trail"]) == 2
        done = events[-1]["data"]
        assert done["final_agent"] == "project_manager"
        assert done["transfer_occurred"] is True

    @pytest.mark.asyncio
    async def test_disabled_agent_apology(self, redis_store):
        chunks = [
            {
                "supervisor": {
                    "next_agent": "FINISH",
                    "handoff_context": {"from_agent": "router", "reason": "agent_disabled"},
                    "agent_trail": [{"agent": "supervisor", "reason": "agent_disabled"}],
                    "hop_count": 1,
                    "current_agent": "supervisor",
                    "messages": [AIMessage(content="Sorry, sales is disabled.")],
                    "disabled_agent": "sales",
                }
            },
        ]
        service = _make_service(redis_store, chunks)
        events = await _collect(service.stream_web_message("web:t3", "buy"))
        names = [e["event"] for e in events]

        assert names == ["ack", "supervisor_decision", "final", "done"]
        assert events[1]["data"]["to_agent"] == "END"
        assert events[1]["data"]["reason"] == "agent_disabled"
        final = events[2]["data"]
        assert final["agent"] == "supervisor"
        assert final["content"] == "Sorry, sales is disabled."
        assert final["disabled_agent"] == "sales"
        done = events[3]["data"]
        assert done["final_agent"] == "supervisor"
        assert done["disabled_agent"] == "sales"
        assert done["transfer_occurred"] is False
        redis_store.set_current_agent.assert_awaited_with("web:t3", "supervisor")

    @pytest.mark.asyncio
    async def test_empty_content_fallback(self, redis_store):
        chunks = [
            {
                "supervisor": {
                    "next_agent": "tech_support",
                    "handoff_context": {"from_agent": "router", "reason": "intent_tech"},
                    "agent_trail": [{"agent": "tech_support", "reason": "intent_tech"}],
                    "hop_count": 1,
                    "current_agent": "supervisor",
                }
            },
            {
                "tech_support": {
                    # No AIMessage with content -> fallback path.
                    "messages": [],
                    "current_agent": "tech_support",
                    "handoff_context": {"reason": "specialist_done"},
                    "next_agent": None,
                }
            },
        ]
        service = _make_service(redis_store, chunks)
        events = await _collect(service.stream_web_message("web:t4", "help"))

        finals = [e for e in events if e["event"] == "final"]
        assert len(finals) == 1
        content = finals[0]["data"]["content"]
        assert "wasn't able to produce" in content
        # Specialist produced no content -> attribution falls back to supervisor.
        assert finals[0]["data"]["agent"] == "supervisor"
        # Fallback persisted to Redis as an AIMessage dict.
        added_types = [call.args[1].get("type") for call in redis_store.add_message.await_args_list]
        # At least one persisted message of type 'ai' (the fallback).
        assert "ai" in added_types

    @pytest.mark.asyncio
    async def test_error_path_emits_error_event(self, redis_store):
        exc = AgentExecutionError("boom", code="agent_failed")
        service = _make_service(redis_store, exc)
        events = await _collect(service.stream_web_message("web:t5", "hi"))
        names = [e["event"] for e in events]

        assert names == ["ack", "error"]
        err = events[1]["data"]
        assert err["code"] == "agent_failed"
        assert err["retriable"] is True

    @pytest.mark.asyncio
    async def test_trail_persisted_on_terminal_message(self, redis_store):
        redis_store.update_last_message_extras = AsyncMock(return_value=True)
        chunks = [
            {
                "supervisor": {
                    "next_agent": "sales",
                    "handoff_context": {"from_agent": None, "reason": "intent_sales"},
                    "agent_trail": [
                        {
                            "hop": 1,
                            "from_agent": None,
                            "to_agent": "sales",
                            "reason": "intent_sales",
                            "ts": "2026-05-02T00:00:00+00:00",
                        }
                    ],
                    "hop_count": 1,
                    "current_agent": "supervisor",
                }
            },
            {
                "sales": {
                    "messages": [AIMessage(content="Pricing details.")],
                    "current_agent": "sales",
                    "handoff_context": {"reason": "needs_pm"},
                    "next_agent": None,
                }
            },
            {
                "supervisor": {
                    "next_agent": "project_manager",
                    "handoff_context": {"from_agent": "sales", "reason": "needs_pm"},
                    "agent_trail": [
                        {
                            "hop": 2,
                            "from_agent": "sales",
                            "to_agent": "project_manager",
                            "reason": "needs_pm",
                            "ts": "2026-05-02T00:00:01+00:00",
                        }
                    ],
                    "hop_count": 2,
                    "current_agent": "supervisor",
                }
            },
            {
                "project_manager": {
                    "messages": [AIMessage(content="Timeline is 2 weeks.")],
                    "current_agent": "project_manager",
                    "handoff_context": {"reason": "specialist_done"},
                    "next_agent": None,
                }
            },
        ]
        service = _make_service(redis_store, chunks)
        events = await _collect(service.stream_web_message("web:t6", "Pricing & timeline?"))

        # Trail persisted exactly once on the terminal message.
        redis_store.update_last_message_extras.assert_awaited_once()
        call = redis_store.update_last_message_extras.await_args
        assert call.args[0] == "web:t6"
        extras = call.args[1]
        assert "trail" in extras
        wire_trail = extras["trail"]
        assert len(wire_trail) == 2
        # Wire shape uses `from`/`to` (frontend ``TrailEntry``), not Python
        # ``from_agent``/``to_agent``.
        assert wire_trail[0] == {
            "hop": 1,
            "from": None,
            "to": "sales",
            "reason": "intent_sales",
            "ts": "2026-05-02T00:00:00+00:00",
        }
        assert wire_trail[1]["from"] == "sales"
        assert wire_trail[1]["to"] == "project_manager"

        # The `final` event also carries the wire-shaped trail.
        finals = [e for e in events if e["event"] == "final"]
        assert finals[0]["data"]["trail"] == wire_trail

    @pytest.mark.asyncio
    async def test_trail_not_persisted_when_empty(self, redis_store):
        """No trail entries -> no rewrite call (defensive: keeps Redis writes
        proportional to actual collaboration)."""
        redis_store.update_last_message_extras = AsyncMock(return_value=True)
        chunks = [
            {
                "supervisor": {
                    "next_agent": "sales",
                    "handoff_context": {"from_agent": None, "reason": "intent_sales"},
                    "agent_trail": [],
                    "hop_count": 1,
                    "current_agent": "supervisor",
                }
            },
            {
                "sales": {
                    "messages": [AIMessage(content="Pricing details.")],
                    "current_agent": "sales",
                    "handoff_context": {"reason": "specialist_done"},
                    "next_agent": None,
                }
            },
        ]
        service = _make_service(redis_store, chunks)
        await _collect(service.stream_web_message("web:t7", "How much?"))
        redis_store.update_last_message_extras.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_passes_thread_id_for_checkpointer(self, redis_store):
        captured: dict = {}

        async def _capturing_astream(state, *, config=None, **kwargs):
            captured["config"] = config
            for _ in []:
                yield  # pragma: no cover

        graph = MagicMock()
        graph.astream = _capturing_astream
        service = ConversationService(
            redis_store=redis_store,
            agent_graph=graph,
            context_builder=MagicMock(),
            supervisor_llm=MagicMock(),
            tool_registry=MagicMock(),
        )
        await _collect(service.stream_web_message("web:thread-xyz", "hi"))
        configurable = captured["config"]["configurable"]
        assert configurable["thread_id"] == "web:thread-xyz"
        assert configurable["checkpoint_ns"] == ""

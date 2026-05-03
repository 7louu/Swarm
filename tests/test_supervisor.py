"""Tests for the supervisor_node orchestrator."""

from __future__ import annotations

from unittest import mock
from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from swarm.agents.errors import AgentExecutionError, AgentLLMError
from swarm.agents.registry import FINISH
from swarm.agents.state import AgentState
from swarm.agents.supervisor import (
    MAX_HOPS,
    _extract_next_agent,
    supervisor_node,
)


def _make_state(message: str = "Hello", **overrides) -> AgentState:
    defaults: AgentState = {
        "messages": [HumanMessage(content=message)],
        "current_agent": "supervisor",
        "session_id": "test-session",
        "next_agent": None,
        "handoff_context": None,
        "agent_trail": [],
        "hop_count": 0,
        "disabled_agent": None,
    }
    defaults.update(overrides)
    return defaults


def _make_config(llm_response, feature_flag_service=None):
    llm = MagicMock()
    if isinstance(llm_response, Exception):
        llm.ainvoke = AsyncMock(side_effect=llm_response)
    else:
        llm.ainvoke = AsyncMock(return_value=AIMessage(content=llm_response))

    context_builder = MagicMock()
    context_builder.build_supervisor_context = MagicMock(return_value=MagicMock())
    context_builder.get_system_prompt = MagicMock(return_value="stub supervisor prompt")

    return {
        "configurable": {
            "supervisor_llm": llm,
            "context_builder": context_builder,
            "feature_flag_service": feature_flag_service,
        }
    }


# ── _extract_next_agent ─────────────────────────────────────────


class TestExtractNextAgent:
    def test_plain_next_agent(self):
        raw = '{"next_agent": "tech_support", "reasoning": "x"}'
        assert _extract_next_agent(raw) == "tech_support"

    def test_uppercase_normalized(self):
        raw = '{"next_agent": "SALES", "reasoning": "x"}'
        assert _extract_next_agent(raw) == "sales"

    def test_finish_uppercase_preserved(self):
        raw = '{"next_agent": "FINISH", "reasoning": "done"}'
        assert _extract_next_agent(raw) == FINISH

    def test_finish_lowercase_normalized_to_uppercase(self):
        raw = '{"next_agent": "finish", "reasoning": "done"}'
        assert _extract_next_agent(raw) == FINISH

    def test_alias_accepted(self):
        raw = '{"next_agent": "project_management", "reasoning": "x"}'
        assert _extract_next_agent(raw) == "project_management"

    def test_unknown_label_accepted(self):
        raw = '{"next_agent": "unknown", "reasoning": "x"}'
        assert _extract_next_agent(raw) == "unknown"

    def test_with_markdown_fences(self):
        raw = '```json\n{"next_agent": "marketing", "reasoning": "x"}\n```'
        assert _extract_next_agent(raw) == "marketing"

    def test_invalid_label_returns_none(self):
        assert _extract_next_agent('{"next_agent": "billing"}') is None

    def test_malformed_json_returns_none(self):
        assert _extract_next_agent("not json") is None

    def test_empty_returns_none(self):
        assert _extract_next_agent("") is None
        assert _extract_next_agent("   ") is None

    def test_missing_keys_returns_none(self):
        assert _extract_next_agent('{"reasoning": "x"}') is None

    def test_non_string_returns_none(self):
        assert _extract_next_agent('{"next_agent": 42}') is None


# ── supervisor_node ─────────────────────────────────────────────


class TestSupervisorNode:
    @pytest.mark.asyncio
    async def test_routes_to_specialist(self):
        config = _make_config('{"next_agent": "sales", "reasoning": "pricing"}')
        state = _make_state("How much does it cost?")

        result = await supervisor_node(state, config)

        assert result["next_agent"] == "sales"
        assert result["current_agent"] == "supervisor"
        assert result["hop_count"] == 1
        assert result["disabled_agent"] is None
        # Trail entry was appended via reducer
        assert len(result["agent_trail"]) == 1
        entry = result["agent_trail"][0]
        assert entry["to_agent"] == "sales"
        assert entry["from_agent"] is None  # first hop
        # Handoff context
        assert result["handoff_context"]["from_agent"] is None
        assert result["handoff_context"]["reason"] == "initial_route"

    @pytest.mark.asyncio
    async def test_alias_resolved_to_canonical(self):
        config = _make_config('{"next_agent": "project_management", "reasoning": "x"}')
        state = _make_state("when is the deadline?")

        result = await supervisor_node(state, config)

        assert result["next_agent"] == "project_manager"

    @pytest.mark.asyncio
    async def test_finish_decision(self):
        config = _make_config('{"next_agent": "FINISH", "reasoning": "done"}')
        state = _make_state("thanks")

        result = await supervisor_node(state, config)

        assert result["next_agent"] == FINISH
        assert result["handoff_context"]["reason"] == "completed"
        # No apology message emitted on a clean FINISH
        assert "messages" not in result

    @pytest.mark.asyncio
    async def test_unknown_intent_emits_apology_and_finishes(self):
        # When `lg_interrupt(...)` is called inside a runnable context, it
        # raises GraphInterrupt to pause the graph. On the second pass
        # (after resume), it returns the resume value and the supervisor
        # falls through to the apology fallback. Here we patch
        # `lg_interrupt` to simulate the post-resume path so the
        # supervisor_node can return its fallback FINISH update.
        config = _make_config('{"next_agent": "unknown", "reasoning": "no fit"}')
        state = _make_state("ramble ramble")

        with mock.patch(
            "swarm.agents.supervisor.lg_interrupt",
            return_value="here is my clarification",
        ) as patched_interrupt:
            result = await supervisor_node(state, config)

        patched_interrupt.assert_called_once()
        interrupt_payload = patched_interrupt.call_args.args[0]
        assert isinstance(interrupt_payload, dict)
        assert "question" in interrupt_payload
        assert "hop" in interrupt_payload

        assert result["next_agent"] == FINISH
        assert result["handoff_context"]["reason"] == "out_of_domain_after_clarify"
        assert "messages" in result
        assert isinstance(result["messages"][0], AIMessage)
        assert "couldn't tell" in result["messages"][0].content.lower()

    @pytest.mark.asyncio
    async def test_unknown_intent_calls_interrupt_with_question_and_hop(self):
        # Verify the interrupt payload shape: the supervisor passes the
        # apology template as `question` and the current hop_count as
        # `hop` so the frontend can render the HITL prompt.
        config = _make_config('{"next_agent": "unknown", "reasoning": "x"}')
        state = _make_state("ramble", hop_count=2)

        with mock.patch(
            "swarm.agents.supervisor.lg_interrupt",
            return_value="user clarifies",
        ) as patched_interrupt:
            await supervisor_node(state, config)

        payload = patched_interrupt.call_args.args[0]
        assert payload["hop"] == 3  # hop_count is incremented at node start
        assert "couldn't tell" in payload["question"].lower()

    @pytest.mark.asyncio
    async def test_parse_error_finishes_with_apology(self):
        config = _make_config("totally not json")
        state = _make_state("vague")

        result = await supervisor_node(state, config)

        assert result["next_agent"] == FINISH
        assert result["handoff_context"]["reason"] == "parse_error"
        assert "messages" in result

    @pytest.mark.asyncio
    async def test_hop_budget_enforced(self):
        config = _make_config('{"next_agent": "sales", "reasoning": "x"}')
        state = _make_state(hop_count=MAX_HOPS)

        result = await supervisor_node(state, config)

        assert result["next_agent"] == FINISH
        assert result["handoff_context"]["reason"] == "hop_budget_exceeded"
        assert result["hop_count"] == MAX_HOPS + 1
        # LLM should not have been invoked
        config["configurable"]["supervisor_llm"].ainvoke.assert_not_called()

    @pytest.mark.asyncio
    async def test_disabled_agent_falls_back_to_finish(self):
        feature_flag_service = MagicMock()
        feature_flag_service.is_enabled = AsyncMock(return_value=False)
        config = _make_config(
            '{"next_agent": "marketing", "reasoning": "x"}',
            feature_flag_service=feature_flag_service,
        )
        state = _make_state("write a post")

        result = await supervisor_node(state, config)

        assert result["next_agent"] == FINISH
        assert result["handoff_context"]["reason"] == "agent_disabled"
        assert result["disabled_agent"] == "marketing"
        assert "messages" in result
        assert "Marketing" in result["messages"][0].content

    @pytest.mark.asyncio
    async def test_feature_flag_lookup_failure_allows_agent(self):
        feature_flag_service = MagicMock()
        feature_flag_service.is_enabled = AsyncMock(side_effect=RuntimeError("db down"))
        config = _make_config(
            '{"next_agent": "tech_support", "reasoning": "x"}',
            feature_flag_service=feature_flag_service,
        )
        state = _make_state("my server is down")

        result = await supervisor_node(state, config)

        assert result["next_agent"] == "tech_support"
        assert result["disabled_agent"] is None

    @pytest.mark.asyncio
    async def test_llm_raises_wraps_in_agent_llm_error(self):
        config = _make_config(RuntimeError("groq down"))
        state = _make_state()

        with pytest.raises(AgentLLMError):
            await supervisor_node(state, config)

    @pytest.mark.asyncio
    async def test_missing_dependencies_raises_agent_execution_error(self):
        config = {"configurable": {"feature_flag_service": None}}
        state = _make_state()

        with pytest.raises(AgentExecutionError):
            await supervisor_node(state, config)

    @pytest.mark.asyncio
    async def test_no_user_message_uses_placeholder(self):
        config = _make_config('{"next_agent": "tech_support", "reasoning": "x"}')
        state = _make_state()
        state["messages"] = []

        result = await supervisor_node(state, config)

        assert result["next_agent"] == "tech_support"

    @pytest.mark.asyncio
    async def test_subsequent_hop_records_from_agent(self):
        # Simulate the supervisor being re-entered after sales answered.
        # PR 2 doesn't actually wire this loop yet, but the node logic should
        # still record from_agent correctly so PR 3 just needs to flip edges.
        config = _make_config('{"next_agent": "tech_support", "reasoning": "x"}')
        state = _make_state(
            "follow up",
            current_agent="sales",
            hop_count=1,
            agent_trail=[
                {
                    "hop": 1,
                    "from_agent": None,
                    "to_agent": "sales",
                    "reason": "initial_route",
                    "ts": "2024-01-01T00:00:00+00:00",
                }
            ],
        )

        result = await supervisor_node(state, config)

        assert result["next_agent"] == "tech_support"
        assert result["hop_count"] == 2
        assert result["agent_trail"][0]["from_agent"] == "sales"
        assert result["handoff_context"]["from_agent"] == "sales"
        assert result["handoff_context"]["reason"] == "supervisor_route"

    async def test_pending_handoff_threaded_into_context(self):
        """Incoming handoff_context with reason=handoff_request must be
        forwarded as `pending_handoff` to build_supervisor_context."""
        config = _make_config('{"next_agent": "sales", "reasoning": "honoring handoff"}')
        state = _make_state(
            "I want pricing",
            current_agent="tech_support",
            hop_count=1,
            agent_trail=[
                {
                    "hop": 1,
                    "from_agent": None,
                    "to_agent": "tech_support",
                    "reason": "initial_route",
                    "ts": "2024-01-01T00:00:00+00:00",
                }
            ],
            handoff_context={
                "reason": "handoff_request",
                "from_agent": "tech_support",
                "target_agent": "sales",
                "handoff_reason": "out_of_scope",
                "summary": "user wants pricing",
            },
        )

        await supervisor_node(state, config)

        cb = config["configurable"]["context_builder"]
        kwargs = cb.build_supervisor_context.call_args.kwargs
        assert kwargs["pending_handoff"] is not None
        assert kwargs["pending_handoff"]["reason"] == "handoff_request"
        assert kwargs["pending_handoff"]["target_agent"] == "sales"

    async def test_pending_handoff_ignored_for_specialist_done(self):
        """Default handback signals (specialist_done) are not forwarded as a
        pending_handoff hint \u2014 the trail already covers them."""
        config = _make_config('{"next_agent": "FINISH", "reasoning": "complete"}')
        state = _make_state(
            "thanks",
            current_agent="tech_support",
            hop_count=1,
            handoff_context={
                "reason": "specialist_done",
                "from_agent": "tech_support",
                "summary": "answered",
            },
        )

        await supervisor_node(state, config)

        cb = config["configurable"]["context_builder"]
        kwargs = cb.build_supervisor_context.call_args.kwargs
        assert kwargs["pending_handoff"] is None

    async def test_supervisor_llm_timeout_finishes_with_apology(self):
        """If the supervisor LLM call exceeds the configured timeout, the
        supervisor must FINISH with reason='supervisor_timeout' and surface
        the hop-budget apology to the user."""
        import asyncio as _asyncio

        async def slow_invoke(_messages):
            await _asyncio.sleep(10)
            return AIMessage(content="never reached")

        llm = MagicMock()
        llm.ainvoke = slow_invoke

        cb = MagicMock()
        cb.build_supervisor_context = MagicMock(return_value=MagicMock())
        cb.get_system_prompt = MagicMock(return_value="stub")

        llm_config = MagicMock()
        llm_config.agent_llm_timeout_seconds = 0.05

        config = {
            "configurable": {
                "supervisor_llm": llm,
                "context_builder": cb,
                "feature_flag_service": None,
                "llm_config": llm_config,
            }
        }
        state = _make_state("hi")

        result = await supervisor_node(state, config)

        assert result["next_agent"] == FINISH
        assert result["handoff_context"]["reason"] == "supervisor_timeout"
        assert result["messages"], "expected an apology AIMessage"

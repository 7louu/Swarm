"""Tests for the LLM-based router_agent_node."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from swarm.agents.errors import AgentExecutionError, AgentLLMError
from swarm.agents.router_agent import _extract_classification, router_agent_node
from swarm.agents.state import AgentState


def _make_state(message: str = "Hello", **overrides) -> AgentState:
    defaults: AgentState = {
        "messages": [HumanMessage(content=message)],
        "current_agent": "router",
        "classification": "unknown",
        "session_id": "test-session",
        "transfer_requested": False,
        "classification_confidence": 0.0,
        "transfer_count": 0,
        "disabled_agent": None,
    }
    defaults.update(overrides)
    return defaults


def _make_config(llm_response: str | Exception):
    llm = MagicMock()
    if isinstance(llm_response, Exception):
        llm.ainvoke = AsyncMock(side_effect=llm_response)
    else:
        llm.ainvoke = AsyncMock(return_value=AIMessage(content=llm_response))

    prompt_manager = MagicMock()
    prompt_manager.get_system_prompt = MagicMock(return_value="stub prompt")

    context_builder = MagicMock()
    context_builder.build_router_context = MagicMock(return_value=MagicMock())

    return {
        "configurable": {
            "feature_flag_service": None,
            "router_llm": llm,
            "prompt_manager": prompt_manager,
            "context_builder": context_builder,
        }
    }


# ── _extract_classification ──────────────────────────────────────


class TestExtractClassification:
    def test_plain_json(self):
        raw = '{"classification": "tech_support", "reasoning": "x"}'
        assert _extract_classification(raw) == "tech_support"

    def test_uppercase_normalized(self):
        raw = '{"classification": "SALES", "reasoning": "x"}'
        assert _extract_classification(raw) == "sales"

    def test_with_markdown_fences(self):
        raw = '```json\n{"classification": "marketing", "reasoning": "x"}\n```'
        assert _extract_classification(raw) == "marketing"

    def test_with_surrounding_text(self):
        raw = 'Sure! Here is the answer: {"classification": "project_management", "reasoning": "x"} Hope this helps.'
        assert _extract_classification(raw) == "project_management"

    def test_invalid_category_returns_none(self):
        raw = '{"classification": "billing", "reasoning": "x"}'
        assert _extract_classification(raw) is None

    def test_malformed_json_returns_none(self):
        assert _extract_classification("not json at all") is None

    def test_empty_returns_none(self):
        assert _extract_classification("") is None
        assert _extract_classification("   ") is None

    def test_missing_classification_key(self):
        assert _extract_classification('{"reasoning": "x"}') is None

    def test_non_string_classification(self):
        assert _extract_classification('{"classification": 42}') is None


# ── router_agent_node ────────────────────────────────────────────


class TestRouterAgentNode:
    @pytest.mark.asyncio
    async def test_valid_llm_response_classifies(self):
        config = _make_config('{"classification": "sales", "reasoning": "pricing question"}')
        state = _make_state("How much does it cost?")

        result = await router_agent_node(state, config)

        assert result["classification"] == "sales"
        assert result["classification_confidence"] == pytest.approx(0.95)
        assert result["current_agent"] == "router"
        assert result["transfer_requested"] is False
        assert result["disabled_agent"] is None

    @pytest.mark.asyncio
    async def test_unparseable_response_falls_back_to_unknown(self):
        config = _make_config("the answer is 42")
        state = _make_state("ambiguous request")

        result = await router_agent_node(state, config)

        assert result["classification"] == "unknown"
        assert result["classification_confidence"] == pytest.approx(0.0)

    @pytest.mark.asyncio
    async def test_invalid_category_falls_back_to_unknown(self):
        config = _make_config('{"classification": "billing", "reasoning": "x"}')
        state = _make_state()

        result = await router_agent_node(state, config)

        assert result["classification"] == "unknown"

    @pytest.mark.asyncio
    async def test_llm_invocation_raises_agent_llm_error(self):
        config = _make_config(RuntimeError("groq down"))
        state = _make_state()

        with pytest.raises(AgentLLMError):
            await router_agent_node(state, config)

    @pytest.mark.asyncio
    async def test_missing_dependencies_raises_agent_execution_error(self):
        config = {"configurable": {"feature_flag_service": None}}
        state = _make_state()

        with pytest.raises(AgentExecutionError):
            await router_agent_node(state, config)

    @pytest.mark.asyncio
    async def test_transfer_count_increments_on_reentry(self):
        config = _make_config('{"classification": "tech_support", "reasoning": "x"}')
        state = _make_state(current_agent="sales", transfer_count=1)

        result = await router_agent_node(state, config)

        assert result["transfer_count"] == 2

    @pytest.mark.asyncio
    async def test_no_user_message_uses_placeholder(self):
        config = _make_config('{"classification": "tech_support", "reasoning": "x"}')
        state = _make_state()
        state["messages"] = []

        result = await router_agent_node(state, config)

        assert result["classification"] == "tech_support"

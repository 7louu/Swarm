"""Unit tests for the marketing agent node."""

from unittest.mock import patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from swarm.agents.marketing_agent import marketing_agent_node
from swarm.agents.state import AgentState


def _make_state(**overrides) -> AgentState:
    defaults: AgentState = {
        "messages": [HumanMessage(content="Write a LinkedIn post about our new feature")],
        "current_agent": "marketing",
        "classification": "marketing",
        "session_id": "test-session",
        "transfer_requested": False,
        "classification_confidence": 0.0,
        "transfer_count": 0,
    }
    defaults.update(overrides)
    return defaults


class TestMarketingAgentNode:
    @pytest.mark.asyncio
    @patch("swarm.agents.marketing_agent.execute_agent_node")
    async def test_delegates_to_execute_agent_node(self, mock_execute):
        expected_result = {
            "messages": [AIMessage(content="Here is your LinkedIn post draft.")],
            "current_agent": "marketing",
            "transfer_requested": False,
        }
        mock_execute.return_value = expected_result

        state = _make_state()
        config = {"configurable": {}}

        result = await marketing_agent_node(state, config)

        assert result == expected_result
        mock_execute.assert_awaited_once_with(
            state=state,
            config=config,
            agent_name="marketing",
            domain="marketing",
            prompt_template_name="marketing",
            context_builder_method="build_marketing_context",
            tool_getter_method="get_marketing_tools",
        )

    @pytest.mark.asyncio
    @patch("swarm.agents.marketing_agent.execute_agent_node")
    async def test_passes_correct_domain(self, mock_execute):
        mock_execute.return_value = {
            "messages": [AIMessage(content="Done")],
            "current_agent": "marketing",
            "transfer_requested": False,
        }

        state = _make_state()
        await marketing_agent_node(state, {"configurable": {}})

        call_kwargs = mock_execute.call_args.kwargs
        assert call_kwargs["domain"] == "marketing"
        assert call_kwargs["prompt_template_name"] == "marketing"
        assert call_kwargs["context_builder_method"] == "build_marketing_context"
        assert call_kwargs["tool_getter_method"] == "get_marketing_tools"

    @pytest.mark.asyncio
    @patch("swarm.agents.marketing_agent.execute_agent_node")
    async def test_propagates_transfer_signal(self, mock_execute):
        mock_execute.return_value = {
            "messages": [AIMessage(content="This is a sales question, not marketing.")],
            "current_agent": "marketing",
            "transfer_requested": True,
        }

        state = _make_state()
        result = await marketing_agent_node(state, {"configurable": {}})

        assert result["transfer_requested"] is True

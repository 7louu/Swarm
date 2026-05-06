"""Unit and integration tests for the marketing agent node."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from swarm.agents.agent_utils import execute_agent_node
from swarm.agents.marketing_agent import marketing_agent_node
from swarm.agents.state import AgentState


def _make_state(**overrides) -> AgentState:
    defaults: AgentState = {
        "messages": [HumanMessage(content="Write a LinkedIn post about our new feature")],
        "current_agent": "marketing",
        "session_id": "test-session",
        "next_agent": None,
        "handoff_context": None,
        "agent_trail": [],
        "hop_count": 1,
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
        }

        state = _make_state()
        await marketing_agent_node(state, {"configurable": {}})

        call_kwargs = mock_execute.call_args.kwargs
        assert call_kwargs["domain"] == "marketing"
        assert call_kwargs["prompt_template_name"] == "marketing"
        assert call_kwargs["context_builder_method"] == "build_marketing_context"
        assert call_kwargs["tool_getter_method"] == "get_marketing_tools"


# ---------------------------------------------------------------------------
# Integration: execute_agent_node wired with marketing params
# ---------------------------------------------------------------------------


def _make_config():
    mock_session = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)

    redis = AsyncMock()
    redis.get_knowledge = AsyncMock(return_value="brand voice content")

    cb = MagicMock()
    cb.build_marketing_context.return_value = MagicMock()
    cb.get_system_prompt.return_value = "You are a marketing agent."

    tr = MagicMock()
    tr.session_factory.return_value = mock_session

    return {
        "configurable": {
            "redis_store": redis,
            "llm_service": MagicMock(),
            "tool_registry": tr,
            "context_builder": cb,
        }
    }


class TestMarketingAgentIntegration:
    @pytest.mark.asyncio
    async def test_marketing_agent_calls_tool_and_returns_response(self):
        """execute_agent_node with marketing params: LLM issues a create_draft tool call."""
        state = _make_state(messages=[HumanMessage(content="Write a LinkedIn post about our AI launch.")])
        config = _make_config()

        mock_tool = MagicMock()
        mock_tool.name = "create_draft"
        mock_tool.description = "Create a content draft."
        mock_tool.args_schema = MagicMock()
        mock_tool.args_schema.model_json_schema.return_value = {
            "type": "object",
            "properties": {"content": {"type": "string"}, "platform": {"type": "string"}},
        }
        mock_tool._arun = AsyncMock(
            return_value=MagicMock(
                success=True,
                data={"draft_id": "draft-1", "status": "pending_approval"},
                error=None,
            )
        )

        config["configurable"]["tool_registry"].get_marketing_tools.return_value = [mock_tool]

        tool_call_response = AIMessage(
            content="",
            tool_calls=[
                {"name": "create_draft", "args": {"content": "Our AI is live!", "platform": "linkedin"}, "id": "tc-1"}
            ],
        )
        final_response = AIMessage(content="Your LinkedIn draft has been created and is pending approval.")

        with patch("swarm.agents.agent_utils.LocalQwenChatModel") as MockLLM:
            mock_llm = AsyncMock()
            mock_llm.ainvoke = AsyncMock(side_effect=[tool_call_response, final_response])
            mock_llm.bind_tools = MagicMock(return_value=mock_llm)
            MockLLM.return_value = mock_llm

            result = await execute_agent_node(
                state=state,
                config=config,
                agent_name="marketing",
                domain="marketing",
                prompt_template_name="marketing",
                context_builder_method="build_marketing_context",
                tool_getter_method="get_marketing_tools",
            )

        assert any(isinstance(m, ToolMessage) for m in result.update["messages"])
        assert result.update["messages"][-1].content == "Your LinkedIn draft has been created and is pending approval."
        mock_tool._arun.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_marketing_agent_uses_build_marketing_context(self):
        """Context builder is called with build_marketing_context, not another domain method."""
        state = _make_state()
        config = _make_config()
        config["configurable"]["tool_registry"].get_marketing_tools.return_value = []

        ai_response = AIMessage(content="Here is your content plan.")

        with patch("swarm.agents.agent_utils.LocalQwenChatModel") as MockLLM:
            mock_llm = AsyncMock()
            mock_llm.ainvoke = AsyncMock(return_value=ai_response)
            mock_llm.bind_tools = MagicMock(return_value=mock_llm)
            MockLLM.return_value = mock_llm

            await execute_agent_node(
                state=state,
                config=config,
                agent_name="marketing",
                domain="marketing",
                prompt_template_name="marketing",
                context_builder_method="build_marketing_context",
                tool_getter_method="get_marketing_tools",
            )

        config["configurable"]["context_builder"].build_marketing_context.assert_called_once()


# ---------------------------------------------------------------------------
# Content generation worker: uses MarketingContext
# ---------------------------------------------------------------------------


class TestContentGenerationWorker:
    @pytest.mark.asyncio
    async def test_generates_draft_with_marketing_context(self):
        """content_generation task calls build_marketing_context and creates a ContentDraft."""
        import uuid

        from swarm.database.models.company_event import CompanyEvent, EventType
        from swarm.workers.tasks.content_generation import content_generation

        event_id = uuid.uuid4()
        mock_event = MagicMock(spec=CompanyEvent)
        mock_event.id = event_id
        mock_event.owner_id = uuid.uuid4()
        mock_event.title = "AI product launch"
        mock_event.description = "We launched our new AI assistant."
        mock_event.source_url = "https://example.com/launch"
        mock_event.type = EventType.PRD

        mock_scalars = MagicMock()
        mock_scalars.first.return_value = mock_event

        mock_execute_result = MagicMock()
        mock_execute_result.scalars.return_value = mock_scalars

        mock_session = AsyncMock()
        mock_session.execute = AsyncMock(return_value=mock_execute_result)
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)

        mock_session_factory = MagicMock(return_value=mock_session)

        mock_ai_message = MagicMock()
        mock_ai_message.content = "Our new AI is transforming the industry.\n#AI #Innovation #Tech"
        mock_ai_message.usage_metadata = {"input_tokens": 100, "output_tokens": 50}

        mock_chat_model = MagicMock()
        mock_chat_model.ainvoke = AsyncMock(return_value=mock_ai_message)

        mock_context_builder = MagicMock()
        mock_context_builder.build_marketing_context.return_value = MagicMock()
        mock_context_builder.get_system_prompt.return_value = "You are a marketing agent."

        ctx = {
            "db_session": mock_session_factory,
            "llm_config": MagicMock(),
            "context_builder": mock_context_builder,
        }

        with patch(
            "swarm.workers.tasks.content_generation.GroqChatModel",
            return_value=mock_chat_model,
        ):
            result = await content_generation(ctx, str(event_id))

        mock_context_builder.build_marketing_context.assert_called_once()
        mock_context_builder.get_system_prompt.assert_called_once_with(
            agent_name="marketing", context=mock_context_builder.build_marketing_context.return_value
        )
        assert result is not None

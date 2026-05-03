from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from swarm.agents.errors import AgentExecutionError
from swarm.api.services.conversation import ConversationService


@pytest.fixture
def mock_redis_store():
    return AsyncMock()


@pytest.fixture
def mock_agent_graph():
    graph = AsyncMock()
    graph.ainvoke.return_value = {
        "messages": [
            HumanMessage(content="Hello"),
            AIMessage(content="Hi there, how can I help?"),
        ],
        "current_agent": "tech_support",
        "agent_trail": [],
    }
    return graph


@pytest.fixture
def mock_chatwoot_client():
    client = AsyncMock()
    client.toggle_typing = AsyncMock()
    client.send_message = AsyncMock()
    return client


@pytest.fixture
def service(mock_redis_store, mock_agent_graph, mock_chatwoot_client):
    return ConversationService(
        redis_store=mock_redis_store,
        agent_graph=mock_agent_graph,
        context_builder=MagicMock(),
        supervisor_llm=MagicMock(),
        tool_registry=MagicMock(),
        llm_service=MagicMock(),
        qdrant_service=MagicMock(),
        chatwoot_client=mock_chatwoot_client,
    )


@pytest.fixture
def service_no_chatwoot(mock_redis_store, mock_agent_graph):
    return ConversationService(
        redis_store=mock_redis_store,
        agent_graph=mock_agent_graph,
        context_builder=MagicMock(),
        supervisor_llm=MagicMock(),
        tool_registry=MagicMock(),
    )


class TestProcessMessage:
    @pytest.mark.asyncio
    async def test_returns_correct_structure(self, service):
        result = await service._process_message("web:abc123", "Hello")

        assert "agent_name" in result
        assert "content" in result
        assert "session_id" in result
        assert "transfer_occurred" in result
        assert "timestamp" in result

    @pytest.mark.asyncio
    async def test_returns_agent_response_content(self, service):
        result = await service._process_message("web:abc123", "Hello")

        assert result["content"] == "Hi there, how can I help?"
        assert result["agent_name"] == "tech_support"
        assert result["session_id"] == "web:abc123"

    @pytest.mark.asyncio
    async def test_no_transfer_when_trail_short(self, service):
        result = await service._process_message("web:abc123", "Hello")

        assert result["transfer_occurred"] is False

    @pytest.mark.asyncio
    async def test_transfer_detected_when_trail_grows(self, service, mock_agent_graph):
        mock_agent_graph.ainvoke.return_value = {
            "messages": [
                HumanMessage(content="Hello"),
                AIMessage(content="Transferring you to sales."),
            ],
            "current_agent": "sales",
            "agent_trail": [{"hop": 1}, {"hop": 2}],
        }

        result = await service._process_message("web:abc123", "Hello")

        assert result["transfer_occurred"] is True
        assert result["agent_name"] == "sales"

    @pytest.mark.asyncio
    async def test_passes_thread_id_for_checkpointer(self, service, mock_agent_graph):
        await service._process_message("web:abc", "Hello")

        configurable = mock_agent_graph.ainvoke.call_args[1]["config"]["configurable"]
        assert configurable["thread_id"] == "web:abc"
        assert configurable["checkpoint_ns"] == ""

    @pytest.mark.asyncio
    async def test_state_input_carries_only_new_user_turn(self, service, mock_agent_graph):
        await service._process_message("web:abc", "Hello")

        invoke_state = mock_agent_graph.ainvoke.call_args[0][0]
        assert invoke_state["session_id"] == "web:abc"
        assert len(invoke_state["messages"]) == 1
        assert isinstance(invoke_state["messages"][0], HumanMessage)
        assert invoke_state["messages"][0].content == "Hello"
        # No `current_agent` is fed in -- the graph reads it from the checkpoint.
        assert "current_agent" not in invoke_state

    @pytest.mark.asyncio
    async def test_does_not_read_or_write_conversation_history_in_redis(self, service, mock_redis_store):
        await service._process_message("web:abc", "Hello")

        assert not mock_redis_store.method_calls, (
            "ConversationService must not touch RedisStore conversation APIs; "
            "the LangGraph checkpointer owns conversation state."
        )

    @pytest.mark.asyncio
    async def test_error_propagates(self, service, mock_agent_graph):
        mock_agent_graph.ainvoke.side_effect = RuntimeError("Graph crashed")

        # Raw exceptions are wrapped in AgentExecutionError so the chat route
        # can translate them into a typed error envelope.
        with pytest.raises(AgentExecutionError, match="Graph crashed"):
            await service._process_message("web:abc", "Hello")

    @pytest.mark.asyncio
    async def test_empty_content_when_last_message_not_ai(self, service, mock_agent_graph):
        mock_agent_graph.ainvoke.return_value = {
            "messages": [HumanMessage(content="Hello")],
            "current_agent": "supervisor",
            "agent_trail": [],
        }

        result = await service._process_message("web:abc", "Hello")

        assert result["content"] == ""


class TestHandleWebMessage:
    @pytest.mark.asyncio
    async def test_delegates_to_process_message(self, service):
        result = await service.handle_web_message("web:abc", "Hello")

        assert result["agent_name"] == "tech_support"
        assert result["content"] == "Hi there, how can I help?"
        assert result["session_id"] == "web:abc"

    @pytest.mark.asyncio
    async def test_no_chatwoot_interaction(self, service, mock_chatwoot_client):
        await service.handle_web_message("web:abc", "Hello")

        mock_chatwoot_client.toggle_typing.assert_not_called()
        mock_chatwoot_client.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_error_propagates_to_caller(self, service, mock_agent_graph):
        mock_agent_graph.ainvoke.side_effect = KeyError("missing_key")

        with pytest.raises(AgentExecutionError) as excinfo:
            await service.handle_web_message("web:abc", "Hello")
        assert excinfo.value.code == "agent_misconfigured"

    @pytest.mark.asyncio
    async def test_works_without_chatwoot_client(self, service_no_chatwoot):
        result = await service_no_chatwoot.handle_web_message("web:abc", "Hello")

        assert result["content"] == "Hi there, how can I help?"


class TestHandleIncomingMessage:
    @pytest.mark.asyncio
    async def test_sends_response_via_chatwoot(self, service, mock_chatwoot_client):
        await service.handle_incoming_message(42, "Hello")

        mock_chatwoot_client.send_message.assert_called_once_with(42, "Hi there, how can I help?")

    @pytest.mark.asyncio
    async def test_toggles_typing(self, service, mock_chatwoot_client):
        await service.handle_incoming_message(42, "Hello")

        mock_chatwoot_client.toggle_typing.assert_any_call(42, typing_status="on")
        mock_chatwoot_client.toggle_typing.assert_any_call(42, typing_status="off")

    @pytest.mark.asyncio
    async def test_uses_chatwoot_prefixed_session_id(self, service, mock_agent_graph):
        await service.handle_incoming_message(42, "Hello")

        invoke_state = mock_agent_graph.ainvoke.call_args[0][0]
        assert invoke_state["session_id"] == "chatwoot:42"
        configurable = mock_agent_graph.ainvoke.call_args[1]["config"]["configurable"]
        assert configurable["thread_id"] == "chatwoot:42"

    @pytest.mark.asyncio
    async def test_sends_error_on_graph_failure(self, service, mock_agent_graph, mock_chatwoot_client):
        mock_agent_graph.ainvoke.side_effect = RuntimeError("boom")

        await service.handle_incoming_message(42, "Hello")

        mock_chatwoot_client.send_message.assert_called_once_with(42, "[An error occurred. Please try again.]")

    @pytest.mark.asyncio
    async def test_sends_error_on_config_key_error(self, service, mock_agent_graph, mock_chatwoot_client):
        mock_agent_graph.ainvoke.side_effect = KeyError("context_builder")

        await service.handle_incoming_message(42, "Hello")

        mock_chatwoot_client.send_message.assert_called_once_with(42, "[Configuration error. Please contact support.]")

    @pytest.mark.asyncio
    async def test_typing_off_even_on_error(self, service, mock_agent_graph, mock_chatwoot_client):
        mock_agent_graph.ainvoke.side_effect = RuntimeError("boom")

        await service.handle_incoming_message(42, "Hello")

        mock_chatwoot_client.toggle_typing.assert_any_call(42, typing_status="off")

    @pytest.mark.asyncio
    async def test_no_send_when_empty_content(self, service, mock_agent_graph, mock_chatwoot_client):
        mock_agent_graph.ainvoke.return_value = {
            "messages": [HumanMessage(content="Hello")],
            "current_agent": "supervisor",
            "agent_trail": [],
        }

        await service.handle_incoming_message(42, "Hello")

        mock_chatwoot_client.send_message.assert_not_called()

    @pytest.mark.asyncio
    async def test_raises_when_no_chatwoot_client(self, service_no_chatwoot):
        with pytest.raises(RuntimeError, match="requires a chatwoot_client"):
            await service_no_chatwoot.handle_incoming_message(42, "Hello")

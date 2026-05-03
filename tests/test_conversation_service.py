from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from swarm.agents.errors import AgentExecutionError
from swarm.api.services.conversation import ConversationService


@pytest.fixture
def mock_redis_store():
    store = AsyncMock()
    store.get_messages.return_value = []
    store.get_current_agent.return_value = None
    store.add_message = AsyncMock()
    store.set_current_agent = AsyncMock()
    return store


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
    async def test_redis_uses_session_id_with_prefix(self, service, mock_redis_store):
        await service._process_message("chatwoot:42", "Hello")

        mock_redis_store.get_messages.assert_called_once_with("chatwoot:42")
        mock_redis_store.get_current_agent.assert_called_once_with("chatwoot:42")
        mock_redis_store.set_current_agent.assert_called_once_with("chatwoot:42", "tech_support")

    @pytest.mark.asyncio
    async def test_redis_uses_web_session_id(self, service, mock_redis_store):
        await service._process_message("web:uuid-123", "Hello")

        mock_redis_store.get_messages.assert_called_once_with("web:uuid-123")
        mock_redis_store.get_current_agent.assert_called_once_with("web:uuid-123")
        mock_redis_store.set_current_agent.assert_called_once_with("web:uuid-123", "tech_support")

    @pytest.mark.asyncio
    async def test_persists_new_messages_to_redis(self, service, mock_redis_store):
        await service._process_message("web:abc", "Hello")

        assert mock_redis_store.add_message.call_count == 2
        calls = mock_redis_store.add_message.call_args_list
        assert calls[0][0][0] == "web:abc"
        assert calls[0][0][1]["type"] == "human"
        assert calls[1][0][0] == "web:abc"
        assert calls[1][0][1]["type"] == "ai"

    @pytest.mark.asyncio
    async def test_loads_existing_history(self, service, mock_redis_store, mock_agent_graph):
        mock_redis_store.get_messages.return_value = [
            {"type": "human", "content": "Previous message"},
            {"type": "ai", "content": "Previous response"},
        ]
        mock_agent_graph.ainvoke.return_value = {
            "messages": [
                HumanMessage(content="Previous message"),
                AIMessage(content="Previous response"),
                HumanMessage(content="New message"),
                AIMessage(content="New response"),
            ],
            "current_agent": "tech_support",
            "agent_trail": [],
        }

        await service._process_message("web:abc", "New message")

        assert mock_redis_store.add_message.call_count == 2
        calls = mock_redis_store.add_message.call_args_list
        assert calls[0][0][1]["content"] == "New message"
        assert calls[1][0][1]["content"] == "New response"

    @pytest.mark.asyncio
    async def test_uses_existing_agent_from_redis(self, service, mock_redis_store, mock_agent_graph):
        mock_redis_store.get_current_agent.return_value = "sales"

        await service._process_message("web:abc", "Hello")

        invoke_state = mock_agent_graph.ainvoke.call_args[0][0]
        assert invoke_state["current_agent"] == "sales"

    @pytest.mark.asyncio
    async def test_defaults_to_supervisor_when_no_agent(self, service, mock_redis_store, mock_agent_graph):
        mock_redis_store.get_current_agent.return_value = None

        await service._process_message("web:abc", "Hello")

        invoke_state = mock_agent_graph.ainvoke.call_args[0][0]
        assert invoke_state["current_agent"] == "supervisor"

    @pytest.mark.asyncio
    async def test_passes_config_with_all_dependencies(self, service, mock_agent_graph):
        await service._process_message("web:abc", "Hello")

        config = mock_agent_graph.ainvoke.call_args[1]["config"]
        configurable = config["configurable"]
        assert "context_builder" in configurable
        assert "supervisor_llm" in configurable
        assert "tool_registry" in configurable
        assert "qdrant_service" in configurable
        assert "redis_store" in configurable
        assert "llm_service" in configurable

    @pytest.mark.asyncio
    async def test_passes_thread_id_for_checkpointer(self, service, mock_agent_graph):
        await service._process_message("web:abc", "Hello")

        configurable = mock_agent_graph.ainvoke.call_args[1]["config"]["configurable"]
        assert configurable["thread_id"] == "web:abc"
        assert configurable["checkpoint_ns"] == ""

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
    async def test_uses_chatwoot_prefixed_session_id(self, service, mock_redis_store):
        await service.handle_incoming_message(42, "Hello")

        mock_redis_store.get_messages.assert_called_once_with("chatwoot:42")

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


class TestMessageConversion:
    def test_dict_to_human_message(self):
        msg = ConversationService._dict_to_base_message({"type": "human", "content": "Hi"})
        assert isinstance(msg, HumanMessage)
        assert msg.content == "Hi"

    def test_dict_to_ai_message_with_tool_calls(self):
        msg = ConversationService._dict_to_base_message(
            {
                "type": "ai",
                "content": "",
                "tool_calls": [{"name": "search", "args": {}, "id": "1"}],
            }
        )
        assert isinstance(msg, AIMessage)
        assert len(msg.tool_calls) == 1

    def test_base_message_to_dict_preserves_type(self):
        result = ConversationService._base_message_to_dict(AIMessage(content="Hello"))
        assert result["type"] == "ai"
        assert result["content"] == "Hello"
        assert "timestamp" in result

    def test_unknown_type_defaults_to_human(self):
        msg = ConversationService._dict_to_base_message({"type": "garbage", "content": "test"})
        assert isinstance(msg, HumanMessage)

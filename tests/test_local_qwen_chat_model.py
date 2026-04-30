from unittest.mock import AsyncMock, MagicMock, create_autospec

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from swarm.integrations.llm.local_qwen_chat_model import LocalQwenChatModel
from swarm.integrations.llm.service import LLMService
from swarm.utils.response import ModelResponse


@pytest.fixture
def mock_llm_service():
    service = create_autospec(LLMService, instance=True)
    service.generate_response.return_value = ModelResponse(
        content="Hello!",
        model_name="test-model",
        generation_time_seconds=0.1,
        input_tokens=5,
        output_tokens=3,
        finish_reason="stop",
        created_at=0,
        tool_calls=[],
    )
    service.generate_async = MagicMock()
    service.generate_async.return_value = service.generate_response.return_value
    return service


@pytest.fixture
def chat_model(mock_llm_service):
    return LocalQwenChatModel(llm_service=mock_llm_service)


# ============================================================
# _parse_messages Tests
# ============================================================


class TestParseMessagesToolCallId:
    def test_tool_message_includes_tool_call_id(self):
        messages = [
            AIMessage(
                content="",
                tool_calls=[{"name": "get_weather", "args": {"city": "Paris"}, "id": "call_123"}],
            ),
            ToolMessage(content='{"temp": 20}', tool_call_id="call_123"),
            HumanMessage(content="Thanks!"),
        ]
        user_msg, history, _ = LocalQwenChatModel._parse_messages(messages)
        tool_entry = history[1]
        assert tool_entry["role"] == "tool"
        assert tool_entry["tool_call_id"] == "call_123"

    def test_ai_message_with_tool_calls_serialized(self):
        messages = [
            AIMessage(
                content="",
                tool_calls=[{"name": "get_weather", "args": {"city": "Paris"}, "id": "call_123"}],
            ),
            ToolMessage(content='{"temp": 20}', tool_call_id="call_123"),
            HumanMessage(content="Thanks!"),
        ]
        _, history, _ = LocalQwenChatModel._parse_messages(messages)
        ai_entry = history[0]
        assert ai_entry["role"] == "assistant"
        assert len(ai_entry["tool_calls"]) == 1
        assert ai_entry["tool_calls"][0]["id"] == "call_123"
        assert ai_entry["tool_calls"][0]["type"] == "function"
        assert ai_entry["tool_calls"][0]["function"]["name"] == "get_weather"

    def test_ai_message_without_tool_calls_has_no_tool_calls_key(self):
        messages = [
            AIMessage(content="Hi there"),
            HumanMessage(content="Hello"),
        ]
        _, history, _ = LocalQwenChatModel._parse_messages(messages)
        ai_entry = history[0]
        assert "tool_calls" not in ai_entry

    def test_system_prompt_still_extracted(self):
        messages = [
            SystemMessage(content="Be helpful."),
            HumanMessage(content="Hello"),
        ]
        _, _, system_prompt = LocalQwenChatModel._parse_messages(messages)
        assert system_prompt == "Be helpful."


# ============================================================
# _generate / _agenerate Tests
# ============================================================


class TestGenerateWithToolCalls:
    def test_tools_forwarded_to_service(self, chat_model, mock_llm_service):
        tools = [{"type": "function", "function": {"name": "get_weather"}}]
        chat_model._generate([HumanMessage(content="Weather?")], tools=tools)

        call_kwargs = mock_llm_service.generate_response.call_args[1]
        assert call_kwargs["tools"] == tools

    def test_no_tools_passes_none(self, chat_model, mock_llm_service):
        chat_model._generate([HumanMessage(content="Hello")])

        call_kwargs = mock_llm_service.generate_response.call_args[1]
        assert call_kwargs["tools"] is None

    def test_tool_calls_in_ai_message(self, chat_model, mock_llm_service):
        mock_llm_service.generate_response.return_value = ModelResponse(
            content="",
            model_name="test-model",
            generation_time_seconds=0.1,
            input_tokens=5,
            output_tokens=10,
            finish_reason="tool_calls",
            created_at=0,
            tool_calls=[{"name": "get_weather", "args": {"city": "Paris"}, "id": "call_1"}],
        )

        result = chat_model._generate([HumanMessage(content="Weather?")])
        ai_msg = result.generations[0].message
        assert isinstance(ai_msg, AIMessage)
        assert len(ai_msg.tool_calls) == 1
        assert ai_msg.tool_calls[0]["name"] == "get_weather"

    def test_no_tool_calls_returns_plain_message(self, chat_model):
        result = chat_model._generate([HumanMessage(content="Hello")])
        ai_msg = result.generations[0].message
        assert isinstance(ai_msg, AIMessage)
        assert ai_msg.content == "Hello!"
        assert ai_msg.tool_calls == []

    @pytest.mark.asyncio
    async def test_agenerate_forwards_tools(self, chat_model, mock_llm_service):
        tools = [{"type": "function", "function": {"name": "search"}}]

        expected_response = ModelResponse(
            content="",
            model_name="test-model",
            generation_time_seconds=0.1,
            input_tokens=5,
            output_tokens=3,
            finish_reason="tool_calls",
            created_at=0,
            tool_calls=[{"name": "search", "args": {"q": "test"}, "id": "call_2"}],
        )
        mock_llm_service.generate_async = AsyncMock(return_value=expected_response)

        result = await chat_model._agenerate([HumanMessage(content="Search")], tools=tools)
        call_kwargs = mock_llm_service.generate_async.call_args[1]
        assert call_kwargs["tools"] == tools
        assert len(result.generations[0].message.tool_calls) == 1

    @pytest.mark.asyncio
    async def test_bind_tools_converts_and_routes_through_agenerate(self, chat_model, mock_llm_service):
        from langchain_core.tools import tool

        @tool
        def search(query: str) -> str:
            """Search the knowledge base."""
            return query

        expected_response = ModelResponse(
            content="ok",
            model_name="test-model",
            generation_time_seconds=0.1,
            input_tokens=1,
            output_tokens=1,
            finish_reason="stop",
            created_at=0,
            tool_calls=[],
        )
        mock_llm_service.generate_async = AsyncMock(return_value=expected_response)

        bound = chat_model.bind_tools([search])
        await bound.ainvoke([HumanMessage(content="hi")])

        call_kwargs = mock_llm_service.generate_async.call_args[1]
        assert call_kwargs["tools"] is not None
        assert call_kwargs["tools"][0]["type"] == "function"
        assert call_kwargs["tools"][0]["function"]["name"] == "search"

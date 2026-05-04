"""Tests for the Groq chat-model wrapper and per-role factory."""

from unittest.mock import MagicMock

import pytest
from langchain_core.messages import HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from swarm.integrations.llm.chat_model_factory import GroqChatModel, make_chat_model
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.local_qwen_chat_model import LocalQwenChatModel


def _groq_config(**overrides) -> LLMIntegrationConfig:
    base = dict(
        local_llm_backend="groq",
        groq_api_key="test-key",
        groq_agent_model="llama-3.3-70b-versatile",
        groq_supervisor_model="llama-3.1-8b-instant",
        groq_temperature=0.7,
        groq_max_tokens=1024,
        groq_request_timeout=30.0,
    )
    base.update(overrides)
    return LLMIntegrationConfig(**base)


def test_make_chat_model_groq_agent_role_uses_agent_model():
    config = _groq_config()
    model = make_chat_model("agent", config)
    assert isinstance(model, GroqChatModel)
    assert model.model_name == "llama-3.3-70b-versatile"


def test_make_chat_model_groq_supervisor_role_uses_supervisor_model():
    config = _groq_config()
    model = make_chat_model("supervisor", config)
    assert isinstance(model, GroqChatModel)
    assert model.model_name == "llama-3.1-8b-instant"


def test_make_chat_model_falls_back_to_local_qwen_for_transformers():
    from swarm.integrations.llm.base import BaseLLMService

    config = LLMIntegrationConfig(local_llm_backend="transformers")
    fake_service = MagicMock(spec=BaseLLMService)
    model = make_chat_model("agent", config, llm_service=fake_service)
    assert isinstance(model, LocalQwenChatModel)
    assert model.llm_service is fake_service


def test_make_chat_model_groq_logs_and_ignores_adapter(caplog):
    config = _groq_config()
    with caplog.at_level("WARNING"):
        model = make_chat_model("agent", config, adapter_name="some-lora")
    assert isinstance(model, GroqChatModel)
    assert any("adapter_name" in rec.message for rec in caplog.records)


@pytest.mark.asyncio
async def test_groq_chat_model_forwards_tools_kwarg():
    config = _groq_config()
    model = make_chat_model("agent", config)

    fake_result = ChatResult(generations=[ChatGeneration(message=HumanMessage(content="ok"))])
    captured: dict = {}

    async def fake_agenerate(messages, stop=None, run_manager=None, **kwargs):
        captured["tools"] = kwargs.get("tools")
        captured["messages"] = messages
        return fake_result

    model._client._agenerate = fake_agenerate

    tools = [{"type": "function", "function": {"name": "do_thing", "parameters": {}}}]
    result = await model._agenerate([HumanMessage(content="hello")], tools=tools)

    assert result is fake_result
    assert captured["tools"] == tools


@pytest.mark.asyncio
async def test_groq_chat_model_surfaces_429_with_retry_after():
    config = _groq_config()
    model = make_chat_model("agent", config)

    fake_response = MagicMock()
    fake_response.status_code = 429
    fake_response.headers = {"retry-after": "12"}
    rate_limit_exc = Exception("rate limited")
    rate_limit_exc.status_code = 429
    rate_limit_exc.response = fake_response

    async def raise_429(*args, **kwargs):
        raise rate_limit_exc

    model._client._agenerate = raise_429

    with pytest.raises(RuntimeError, match=r"Groq rate limit hit \(HTTP 429\).*retry-after=12s"):
        await model._agenerate([HumanMessage(content="hi")])


@pytest.mark.asyncio
async def test_groq_chat_model_passes_through_non_429_errors():
    config = _groq_config()
    model = make_chat_model("agent", config)

    async def raise_other(*args, **kwargs):
        raise ValueError("boom")

    model._client._agenerate = raise_other

    with pytest.raises(ValueError, match="boom"):
        await model._agenerate([HumanMessage(content="hi")])


def test_make_chat_model_requires_llm_service_for_local_backends():
    config = LLMIntegrationConfig(local_llm_backend="transformers")
    with pytest.raises(ValueError, match="llm_service is required"):
        make_chat_model("agent", config, llm_service=None)


def test_make_chat_model_requires_config_for_groq():
    # No config object -> falls back to "transformers" path which then needs llm_service.
    with pytest.raises(ValueError):
        make_chat_model("agent", config=None, llm_service=None)


@pytest.mark.asyncio
async def test_groq_chat_model_bind_tools_forwards_openai_schema_via_self():
    """`bind_tools` should convert tools to OpenAI format and route through our wrapper's `_agenerate`."""
    from langchain_core.tools import tool

    @tool
    def search_kb(query: str) -> str:
        """Search the knowledge base."""
        return query

    config = _groq_config()
    model = make_chat_model("agent", config)

    fake_result = ChatResult(generations=[ChatGeneration(message=HumanMessage(content="ok"))])
    captured: dict = {}

    async def fake_agenerate(messages, stop=None, run_manager=None, **kwargs):
        captured["tools"] = kwargs.get("tools")
        return fake_result

    model._client._agenerate = fake_agenerate

    bound = model.bind_tools([search_kb])
    await bound.ainvoke([HumanMessage(content="hi")])

    assert captured["tools"] is not None
    assert captured["tools"][0]["type"] == "function"
    assert captured["tools"][0]["function"]["name"] == "search_kb"


@pytest.mark.asyncio
async def test_groq_chat_model_astream_yields_per_token_chunks():
    """`_astream` should re-yield ChatGenerationChunk objects from the underlying ChatGroq client."""
    from langchain_core.messages import AIMessageChunk
    from langchain_core.outputs import ChatGenerationChunk

    config = _groq_config()
    model = make_chat_model("agent", config)

    chunks_to_yield = [
        ChatGenerationChunk(message=AIMessageChunk(content="Hel")),
        ChatGenerationChunk(message=AIMessageChunk(content="lo")),
        ChatGenerationChunk(message=AIMessageChunk(content="!")),
    ]

    async def fake_astream(messages, stop=None, run_manager=None, **kwargs):
        for c in chunks_to_yield:
            yield c

    model._client._astream = fake_astream

    received: list[str] = []
    async for chunk in model._astream([HumanMessage(content="hi")]):
        received.append(chunk.message.content)

    assert received == ["Hel", "lo", "!"]


@pytest.mark.asyncio
async def test_groq_chat_model_astream_surfaces_429():
    config = _groq_config()
    model = make_chat_model("agent", config)

    response = MagicMock()
    response.status_code = 429
    response.headers = {"retry-after": "5"}
    err = Exception("rate limited")
    err.response = response

    async def raise_429(*args, **kwargs):
        raise err
        yield  # pragma: no cover - make this an async generator

    model._client._astream = raise_429

    with pytest.raises(RuntimeError, match="429"):
        async for _ in model._astream([HumanMessage(content="hi")]):
            pass

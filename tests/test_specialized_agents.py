from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from swarm.agents.agent_utils import SANITIZED_ERROR_MESSAGE, execute_agent_node
from swarm.agents.state import AgentState


def _make_state(**overrides) -> AgentState:
    defaults: AgentState = {
        "messages": [HumanMessage(content="Hello")],
        "current_agent": "router",
        "classification": "tech_support",
        "session_id": "test-session",
        "transfer_requested": False,
        "classification_confidence": 0.9,
        "transfer_count": 0,
    }
    defaults.update(overrides)
    return defaults


def _make_config(
    redis_store=None,
    llm_service=None,
    tool_registry=None,
    context_builder=None,
):
    return {
        "configurable": {
            "redis_store": redis_store or AsyncMock(),
            "llm_service": llm_service or MagicMock(),
            "tool_registry": tool_registry or MagicMock(),
            "context_builder": context_builder or MagicMock(),
        }
    }


def _setup_mocks(config, response_content="Here is the answer.", tool_calls=None):
    redis = config["configurable"]["redis_store"]
    redis.get_knowledge = AsyncMock(return_value="cached knowledge")

    cb = config["configurable"]["context_builder"]
    cb.build_tech_support_context.return_value = MagicMock()
    cb.get_system_prompt.return_value = "You are tech support."

    tr = config["configurable"]["tool_registry"]
    mock_session = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)
    tr.session_factory.return_value = mock_session

    tr.get_tech_support_tools.return_value = []

    ai_response = AIMessage(content=response_content, tool_calls=tool_calls or [])

    return ai_response


@pytest.mark.asyncio
async def test_basic_response():
    state = _make_state()
    config = _make_config()
    ai_response = _setup_mocks(config)

    with patch("swarm.agents.agent_utils.LocalQwenChatModel") as MockLLM:
        mock_llm_instance = AsyncMock()
        mock_llm_instance.ainvoke = AsyncMock(return_value=ai_response)
        MockLLM.return_value = mock_llm_instance

        result = await execute_agent_node(
            state=state,
            config=config,
            agent_name="tech_support",
            domain="support",
            prompt_template_name="tech_support",
            context_builder_method="build_tech_support_context",
            tool_getter_method="get_tech_support_tools",
        )

    assert result["current_agent"] == "tech_support"
    assert result["transfer_requested"] is False
    assert len(result["messages"]) == 1
    assert result["messages"][0].content == "Here is the answer."


@pytest.mark.asyncio
async def test_router_mode_is_single_shot():
    """Router-mode specialists never request transfer in PR 3+.

    The legacy [TRANSFER] sentinel was deleted; router-mode runs are
    single-shot. Multi-agent loops are exclusively the supervisor graph's
    responsibility.
    """
    state = _make_state()
    config = _make_config()
    _setup_mocks(config)

    ai_response = AIMessage(content="[TRANSFER] That's a question for our sales team.")

    with patch("swarm.agents.agent_utils.LocalQwenChatModel") as MockLLM:
        mock_llm_instance = AsyncMock()
        mock_llm_instance.ainvoke = AsyncMock(return_value=ai_response)
        MockLLM.return_value = mock_llm_instance

        result = await execute_agent_node(
            state=state,
            config=config,
            agent_name="tech_support",
            domain="support",
            prompt_template_name="tech_support",
            context_builder_method="build_tech_support_context",
            tool_getter_method="get_tech_support_tools",
        )

    assert result["transfer_requested"] is False
    # Content is preserved verbatim; we no longer strip the sentinel.
    assert "sales team" in result["messages"][-1].content


@pytest.mark.asyncio
async def test_tool_execution():
    state = _make_state()
    config = _make_config()
    _setup_mocks(config)

    mock_tool = MagicMock()
    mock_tool.name = "search_kb"
    mock_tool.description = "Search the knowledge base"
    mock_tool.args_schema = MagicMock()
    mock_tool.args_schema.model_json_schema.return_value = {
        "type": "object",
        "properties": {"query": {"type": "string"}},
    }
    mock_tool._arun = AsyncMock(return_value="Found: DNS settings guide")

    tr = config["configurable"]["tool_registry"]
    tr.get_tech_support_tools.return_value = [mock_tool]

    tool_call_response = AIMessage(
        content="",
        tool_calls=[{"name": "search_kb", "args": {"query": "DNS"}, "id": "tc-1"}],
    )
    final_response = AIMessage(content="Based on the KB: configure DNS at...")

    with patch("swarm.agents.agent_utils.LocalQwenChatModel") as MockLLM:
        mock_llm_instance = AsyncMock()
        mock_llm_instance.ainvoke = AsyncMock(side_effect=[tool_call_response, final_response])
        mock_llm_instance.bind_tools = MagicMock(return_value=mock_llm_instance)
        MockLLM.return_value = mock_llm_instance

        result = await execute_agent_node(
            state=state,
            config=config,
            agent_name="tech_support",
            domain="support",
            prompt_template_name="tech_support",
            context_builder_method="build_tech_support_context",
            tool_getter_method="get_tech_support_tools",
        )

    assert result["transfer_requested"] is False
    assert any(isinstance(m, ToolMessage) for m in result["messages"])
    assert result["messages"][-1].content == "Based on the KB: configure DNS at..."
    mock_tool._arun.assert_awaited_once_with(query="DNS")


@pytest.mark.asyncio
async def test_error_returns_sanitized_message():
    state = _make_state()
    config = _make_config()

    redis = config["configurable"]["redis_store"]
    redis.get_knowledge = AsyncMock(side_effect=RuntimeError("connection lost"))

    result = await execute_agent_node(
        state=state,
        config=config,
        agent_name="tech_support",
        domain="support",
        prompt_template_name="tech_support",
        context_builder_method="build_tech_support_context",
        tool_getter_method="get_tech_support_tools",
    )

    assert result["current_agent"] == "tech_support"
    # PR 3: router-mode errors are single-shot — no transfer.
    assert result["transfer_requested"] is False
    assert result["messages"][0].content == SANITIZED_ERROR_MESSAGE
    assert "connection lost" not in result["messages"][0].content


@pytest.mark.asyncio
async def test_redis_knowledge_passed_to_context_builder():
    state = _make_state()
    config = _make_config()
    _setup_mocks(config)

    redis = config["configurable"]["redis_store"]
    redis.get_knowledge = AsyncMock(return_value="cached knowledge blob")

    ai_response = AIMessage(content="Got it.")

    with patch("swarm.agents.agent_utils.LocalQwenChatModel") as MockLLM:
        mock_llm_instance = AsyncMock()
        mock_llm_instance.ainvoke = AsyncMock(return_value=ai_response)
        MockLLM.return_value = mock_llm_instance

        await execute_agent_node(
            state=state,
            config=config,
            agent_name="tech_support",
            domain="support",
            prompt_template_name="tech_support",
            context_builder_method="build_tech_support_context",
            tool_getter_method="get_tech_support_tools",
        )

    cb = config["configurable"]["context_builder"]
    cb.build_tech_support_context.assert_called_once_with(knowledge_override="cached knowledge blob", user_pref=None)


@pytest.mark.asyncio
async def test_adapter_name_passed_to_llm():
    state = _make_state()
    config = _make_config()
    _setup_mocks(config)

    ai_response = AIMessage(content="Great deal!")

    with patch("swarm.agents.agent_utils.LocalQwenChatModel") as MockLLM:
        mock_llm_instance = AsyncMock()
        mock_llm_instance.ainvoke = AsyncMock(return_value=ai_response)
        MockLLM.return_value = mock_llm_instance

        await execute_agent_node(
            state=state,
            config=config,
            agent_name="sales",
            domain="sales",
            prompt_template_name="sales",
            context_builder_method="build_tech_support_context",
            tool_getter_method="get_tech_support_tools",
            adapter_name="sales",
        )

    MockLLM.assert_called_once_with(
        llm_service=config["configurable"]["llm_service"],
        adapter_name="sales",
    )


@pytest.mark.asyncio
async def test_tool_loop_cap_reached():
    """When the LLM returns tool calls on every iteration, the loop stops at MAX_TOOL_ITERATIONS."""
    from swarm.agents.agent_utils import MAX_TOOL_ITERATIONS

    state = _make_state()
    config = _make_config()
    _setup_mocks(config)

    mock_tool = MagicMock()
    mock_tool.name = "search_kb"
    mock_tool.description = "Search the knowledge base"
    mock_tool.args_schema = MagicMock()
    mock_tool.args_schema.model_json_schema.return_value = {
        "type": "object",
        "properties": {"query": {"type": "string"}},
    }
    mock_tool._arun = AsyncMock(return_value="result")

    tr = config["configurable"]["tool_registry"]
    tr.get_tech_support_tools.return_value = [mock_tool]

    tool_call_response = AIMessage(
        content="",
        tool_calls=[{"name": "search_kb", "args": {"query": "q"}, "id": "tc-1"}],
    )

    with patch("swarm.agents.agent_utils.LocalQwenChatModel") as MockLLM:
        mock_llm_instance = AsyncMock()
        mock_llm_instance.ainvoke = AsyncMock(return_value=tool_call_response)
        mock_llm_instance.bind_tools = MagicMock(return_value=mock_llm_instance)
        MockLLM.return_value = mock_llm_instance

        result = await execute_agent_node(
            state=state,
            config=config,
            agent_name="tech_support",
            domain="support",
            prompt_template_name="tech_support",
            context_builder_method="build_tech_support_context",
            tool_getter_method="get_tech_support_tools",
        )

    assert mock_llm_instance.ainvoke.await_count == MAX_TOOL_ITERATIONS
    assert mock_tool._arun.await_count == MAX_TOOL_ITERATIONS
    assert result["current_agent"] == "tech_support"

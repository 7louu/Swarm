"""Tests for execute_agent_node in supervisor mode.

In supervisor mode the specialist returns a `Command` (not a dict) and
the routing decision encodes one of:

- finish_turn signal -> Command(goto=END), reason="specialist_done"
- request_handoff signal -> Command(goto="supervisor"),
  reason="handoff_request", target_agent populated
- request_handoff with invalid target -> error ToolMessage, no signal
  captured, default handback path
- no signal (default) -> Command(goto="supervisor"),
  reason="default_handback"
- exception -> Command(goto="supervisor"), reason="specialist_error"
- LLM timeout -> Command(goto="supervisor"), reason="timeout"
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph import END
from langgraph.types import Command

from swarm.agents.agent_utils import (
    SANITIZED_ERROR_MESSAGE,
    SUPERVISOR_ADDENDUM,
    execute_agent_node,
)
from swarm.agents.state import AgentState


def _make_state(**overrides) -> AgentState:
    defaults: AgentState = {
        "messages": [HumanMessage(content="Hello")],
        "current_agent": "supervisor",
        "session_id": "test-session",
        "next_agent": "tech_support",
        "handoff_context": None,
        "agent_trail": [],
        "hop_count": 1,
    }
    defaults.update(overrides)
    return defaults


def _make_config(graph_mode: str = "supervisor"):
    redis = AsyncMock()
    redis.get_knowledge = AsyncMock(return_value="cached knowledge")

    cb = MagicMock()
    cb.build_tech_support_context.return_value = MagicMock()
    cb.get_system_prompt.return_value = "You are tech support."

    tr = MagicMock()
    mock_session = AsyncMock()
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)
    tr.session_factory.return_value = mock_session
    tr.get_tech_support_tools.return_value = []

    return {
        "configurable": {
            "redis_store": redis,
            "llm_service": MagicMock(),
            "tool_registry": tr,
            "context_builder": cb,
            "graph_mode": graph_mode,
        }
    }


def _patch_llm(responses):
    """Patch LocalQwenChatModel to return the given AIMessage(s) in order."""
    mock_llm_instance = AsyncMock()
    if isinstance(responses, list):
        mock_llm_instance.ainvoke = AsyncMock(side_effect=responses)
    else:
        mock_llm_instance.ainvoke = AsyncMock(return_value=responses)
    mock_llm_instance.bind_tools = MagicMock(return_value=mock_llm_instance)
    return patch("swarm.agents.agent_utils.LocalQwenChatModel", return_value=mock_llm_instance)


async def _run(state, config):
    return await execute_agent_node(
        state=state,
        config=config,
        agent_name="tech_support",
        domain="support",
        prompt_template_name="tech_support",
        context_builder_method="build_tech_support_context",
        tool_getter_method="get_tech_support_tools",
    )


@pytest.mark.asyncio
async def test_router_mode_returns_dict():
    config = _make_config(graph_mode="router")
    response = AIMessage(content="Done.")
    with _patch_llm(response):
        result = await _run(_make_state(), config)
    assert isinstance(result, dict)
    assert result["current_agent"] == "tech_support"
    assert result["transfer_requested"] is False


@pytest.mark.asyncio
async def test_supervisor_mode_finish_turn_returns_command_to_end():
    config = _make_config()
    response = AIMessage(
        content="Here is your answer.",
        tool_calls=[{"name": "finish_turn", "args": {"summary": "answered DNS question"}, "id": "tc-1"}],
    )
    with _patch_llm(response):
        result = await _run(_make_state(), config)
    assert isinstance(result, Command)
    assert result.goto == END
    assert result.update["current_agent"] == "tech_support"
    assert result.update["next_agent"] is None
    assert result.update["handoff_context"]["reason"] == "specialist_done"
    assert result.update["handoff_context"]["from_agent"] == "tech_support"


@pytest.mark.asyncio
async def test_supervisor_mode_request_handoff_returns_command_to_supervisor():
    config = _make_config()
    response = AIMessage(
        content="I'll route this.",
        tool_calls=[
            {
                "name": "request_handoff",
                "args": {
                    "target_agent": "sales",
                    "reason": "out_of_scope",
                    "context_summary": "user wants pricing",
                },
                "id": "tc-1",
            }
        ],
    )
    with _patch_llm(response):
        result = await _run(_make_state(), config)
    assert isinstance(result, Command)
    assert result.goto == "supervisor"
    handoff = result.update["handoff_context"]
    assert handoff["reason"] == "handoff_request"
    assert handoff["target_agent"] == "sales"
    assert handoff["from_agent"] == "tech_support"


@pytest.mark.asyncio
async def test_supervisor_mode_request_handoff_invalid_target_emits_error_message():
    config = _make_config()
    # Two LLM calls: first calls request_handoff with bad target, second
    # responds normally without any signal -> default handback.
    bad_call = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "request_handoff",
                "args": {
                    "target_agent": "nonexistent",
                    "reason": "x",
                    "context_summary": "y",
                },
                "id": "tc-1",
            }
        ],
    )
    follow_up = AIMessage(content="Sorry, I'll handle this myself.")
    with _patch_llm([bad_call, follow_up]):
        result = await _run(_make_state(), config)
    # The error ToolMessage was appended; specialist defaulted to handback.
    assert isinstance(result, Command)
    assert result.goto == "supervisor"
    assert result.update["handoff_context"]["reason"] == "default_handback"
    tool_msgs = [m for m in result.update["messages"] if isinstance(m, ToolMessage)]
    assert any("unknown target_agent" in str(m.content) for m in tool_msgs)


@pytest.mark.asyncio
async def test_supervisor_mode_default_handback_when_no_signal():
    config = _make_config()
    response = AIMessage(content="Plain reply, no tool calls.")
    with _patch_llm(response):
        result = await _run(_make_state(), config)
    assert isinstance(result, Command)
    assert result.goto == "supervisor"
    assert result.update["handoff_context"]["reason"] == "default_handback"
    assert result.update["handoff_context"]["from_agent"] == "tech_support"


@pytest.mark.asyncio
async def test_supervisor_mode_exception_returns_command_with_specialist_error():
    config = _make_config()
    config["configurable"]["redis_store"].get_knowledge = AsyncMock(side_effect=RuntimeError("boom"))
    result = await _run(_make_state(), config)
    assert isinstance(result, Command)
    assert result.goto == "supervisor"
    assert result.update["handoff_context"]["reason"] == "specialist_error"
    assert result.update["handoff_context"]["error_class"] == "RuntimeError"
    assert result.update["messages"][0].content == SANITIZED_ERROR_MESSAGE


@pytest.mark.asyncio
async def test_supervisor_mode_llm_timeout_returns_command_with_timeout():
    config = _make_config()

    async def slow_invoke(messages):
        await asyncio.sleep(10)
        return AIMessage(content="never reached")

    mock_llm_instance = AsyncMock()
    mock_llm_instance.ainvoke = slow_invoke
    mock_llm_instance.bind_tools = MagicMock(return_value=mock_llm_instance)

    # Force a tiny timeout via llm_config-like object.
    llm_config = MagicMock()
    llm_config.local_llm_backend = "transformers"
    llm_config.agent_llm_timeout_seconds = 0.05
    llm_config.agent_tool_timeout_seconds = 0.05
    config["configurable"]["llm_config"] = llm_config

    with patch("swarm.agents.agent_utils.LocalQwenChatModel", return_value=mock_llm_instance):
        result = await _run(_make_state(), config)
    assert isinstance(result, Command)
    assert result.goto == "supervisor"
    assert result.update["handoff_context"]["reason"] == "timeout"
    assert result.update["handoff_context"]["error_class"] == "TimeoutError"


@pytest.mark.asyncio
async def test_tool_timeout_emits_tool_message_loop_continues():
    config = _make_config()

    async def slow_tool(**_kwargs):
        await asyncio.sleep(10)
        return "never"

    mock_tool = MagicMock()
    mock_tool.name = "search_kb"
    mock_tool.description = "Search KB"
    mock_tool.args_schema = MagicMock()
    mock_tool.args_schema.model_json_schema.return_value = {
        "type": "object",
        "properties": {"q": {"type": "string"}},
    }
    mock_tool._arun = slow_tool
    config["configurable"]["tool_registry"].get_tech_support_tools.return_value = [mock_tool]

    llm_config = MagicMock()
    llm_config.local_llm_backend = "transformers"
    llm_config.agent_llm_timeout_seconds = 5.0
    llm_config.agent_tool_timeout_seconds = 0.05
    config["configurable"]["llm_config"] = llm_config

    tool_call_msg = AIMessage(
        content="",
        tool_calls=[{"name": "search_kb", "args": {"q": "x"}, "id": "tc-1"}],
    )
    follow_up = AIMessage(
        content="Acknowledging.",
        tool_calls=[{"name": "finish_turn", "args": {"summary": "done"}, "id": "tc-2"}],
    )
    with _patch_llm([tool_call_msg, follow_up]):
        result = await _run(_make_state(), config)
    # Tool timeout should NOT short-circuit to specialist_error; loop continues.
    assert isinstance(result, Command)
    assert result.goto == END
    assert result.update["handoff_context"]["reason"] == "specialist_done"
    tool_msgs = [m for m in result.update["messages"] if isinstance(m, ToolMessage)]
    assert any("timed out" in str(m.content) for m in tool_msgs)


@pytest.mark.asyncio
async def test_supervisor_addendum_appended_only_in_supervisor_mode():
    config = _make_config(graph_mode="supervisor")
    cb = config["configurable"]["context_builder"]
    cb.get_system_prompt.return_value = "You are tech support."
    _response = AIMessage(content="ok")

    captured = {}

    def capture_invoke(messages):
        captured["system"] = messages[0].content
        return AIMessage(content="ok")

    mock_llm = AsyncMock()
    mock_llm.ainvoke = AsyncMock(side_effect=lambda m: capture_invoke(m))
    mock_llm.bind_tools = MagicMock(return_value=mock_llm)
    with patch("swarm.agents.agent_utils.LocalQwenChatModel", return_value=mock_llm):
        await _run(_make_state(), config)
    assert SUPERVISOR_ADDENDUM in captured["system"]

    # Now router mode should NOT see the addendum.
    config2 = _make_config(graph_mode="router")
    captured2 = {}
    mock_llm2 = AsyncMock()
    mock_llm2.ainvoke = AsyncMock(
        side_effect=lambda m: (captured2.update({"system": m[0].content}), AIMessage(content="ok"))[1]
    )
    mock_llm2.bind_tools = MagicMock(return_value=mock_llm2)
    with patch("swarm.agents.agent_utils.LocalQwenChatModel", return_value=mock_llm2):
        await _run(_make_state(), config2)
    assert SUPERVISOR_ADDENDUM not in captured2["system"]


@pytest.mark.asyncio
async def test_handoff_tools_injected_only_in_supervisor_mode():
    config = _make_config(graph_mode="supervisor")
    captured_tools = {}
    mock_llm = AsyncMock()
    mock_llm.ainvoke = AsyncMock(return_value=AIMessage(content="ok"))

    def fake_bind_tools(tools):
        captured_tools["names"] = [t.name for t in tools]
        return mock_llm

    mock_llm.bind_tools = MagicMock(side_effect=fake_bind_tools)
    with patch("swarm.agents.agent_utils.LocalQwenChatModel", return_value=mock_llm):
        await _run(_make_state(), config)
    assert "finish_turn" in captured_tools["names"]
    assert "request_handoff" in captured_tools["names"]

    # Router mode: no handoff tools.
    config2 = _make_config(graph_mode="router")
    captured_tools2 = {}
    mock_llm2 = AsyncMock()
    mock_llm2.ainvoke = AsyncMock(return_value=AIMessage(content="ok"))

    def fake_bind_tools2(tools):
        captured_tools2["names"] = [t.name for t in tools]
        return mock_llm2

    mock_llm2.bind_tools = MagicMock(side_effect=fake_bind_tools2)
    with patch("swarm.agents.agent_utils.LocalQwenChatModel", return_value=mock_llm2):
        await _run(_make_state(), config2)
    # In router mode, no tools registered + no addendum means bind_tools may
    # not even be called (empty list short-circuits in execute_agent_node).
    assert captured_tools2.get("names", []) == []

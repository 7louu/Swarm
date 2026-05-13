from unittest.mock import AsyncMock, MagicMock

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from swarm.agents.registry import FINISH
from swarm.agents.supervisor import MAX_HOPS, supervisor_node


def _state(message="hi", **overrides):
    state = {
        "messages": [HumanMessage(content=message)],
        "current_agent": "supervisor",
        "session_id": "test-session",
        "next_agent": None,
        "handoff_context": None,
        "agent_trail": [],
        "hop_count": 0,
        "disabled_agent": None,
    }
    state.update(overrides)
    return state


def _config(llm_response, feature_flag_service=None):
    llm = MagicMock()
    if isinstance(llm_response, Exception):
        llm.ainvoke = AsyncMock(side_effect=llm_response)
    else:
        llm.ainvoke = AsyncMock(return_value=AIMessage(content=llm_response))
    cb = MagicMock()
    cb.build_supervisor_context = MagicMock(return_value=MagicMock())
    cb.get_system_prompt = MagicMock(return_value="stub")
    return {
        "configurable": {
            "supervisor_llm": llm,
            "context_builder": cb,
            "feature_flag_service": feature_flag_service,
        }
    }


@pytest.mark.unit
async def test_routes_to_resolved_specialist_on_valid_label():
    result = await supervisor_node(_state(), _config('{"next_agent": "sales"}'))
    assert result["next_agent"] == "sales"
    assert result["hop_count"] == 1


@pytest.mark.unit
async def test_finish_label_terminates_turn():
    result = await supervisor_node(_state(), _config('{"next_agent": "FINISH"}'))
    assert result["next_agent"] == FINISH
    assert "messages" not in result


@pytest.mark.unit
async def test_unparseable_response_falls_back_to_finish_with_apology():
    result = await supervisor_node(_state(), _config("garbage output"))
    assert result["next_agent"] == FINISH
    assert result["handoff_context"]["reason"] == "parse_error"
    assert result["messages"][0].content


@pytest.mark.unit
async def test_hop_budget_exceeded_forces_finish_without_llm_call():
    config = _config('{"next_agent": "sales"}')
    result = await supervisor_node(_state(hop_count=MAX_HOPS), config)
    assert result["next_agent"] == FINISH
    config["configurable"]["supervisor_llm"].ainvoke.assert_not_called()


@pytest.mark.unit
async def test_disabled_agent_via_feature_flag_finishes_with_disabled_message():
    flag_service = MagicMock()
    flag_service.is_enabled = AsyncMock(return_value=False)
    result = await supervisor_node(_state(), _config('{"next_agent": "sales"}', flag_service))
    assert result["next_agent"] == FINISH
    assert result["disabled_agent"] == "sales"


@pytest.mark.unit
async def test_llm_timeout_returns_finish_with_apology():
    import asyncio

    result = await supervisor_node(_state(), _config(asyncio.TimeoutError()))
    assert result["next_agent"] == FINISH
    assert result["handoff_context"]["reason"] == "supervisor_timeout"

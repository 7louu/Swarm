import pytest
from pydantic import ValidationError

from swarm.agents.handoff_tools import (
    FINISH_TURN_TOOL_NAME,
    REQUEST_HANDOFF_TOOL_NAME,
    FinishTurnInput,
    FinishTurnTool,
    RequestHandoffInput,
    RequestHandoffTool,
)


@pytest.mark.unit
async def test_finish_turn_tool_returns_success_with_signal():
    tool = FinishTurnTool()
    response = await tool._arun(summary="resolved the issue")
    assert tool.name == FINISH_TURN_TOOL_NAME
    assert response.success is True
    assert response.data["signal"] == "finish_turn"
    assert response.data["summary"] == "resolved the issue"


@pytest.mark.unit
async def test_request_handoff_tool_accepts_known_target():
    tool = RequestHandoffTool()
    response = await tool._arun(target_agent="sales", reason="needs_pricing", context_summary="user asked about plans")
    assert tool.name == REQUEST_HANDOFF_TOOL_NAME
    assert response.success is True
    assert response.data["target_agent"] == "sales"


@pytest.mark.unit
async def test_request_handoff_tool_rejects_unknown_target():
    tool = RequestHandoffTool()
    response = await tool._arun(target_agent="nope", reason="x", context_summary="y")
    assert response.success is False
    assert "Unknown target_agent" in response.error


@pytest.mark.unit
def test_input_schemas_enforce_length_limits():
    with pytest.raises(ValidationError):
        FinishTurnInput(summary="")
    with pytest.raises(ValidationError):
        RequestHandoffInput(target_agent="sales", reason="", context_summary="ok")

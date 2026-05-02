"""Tests for handoff signal tools.

These tools are inert markers; they exist so a specialist's LLM can emit a
structured tool_call that PR 3's agent_utils will detect. PR 2 just verifies
their schema, validation, and ToolResponse shape.
"""

from __future__ import annotations

import pytest

from swarm.agents.handoff_tools import (
    FINISH_TURN_TOOL_NAME,
    REQUEST_HANDOFF_TOOL_NAME,
    FinishTurnInput,
    FinishTurnTool,
    RequestHandoffInput,
    RequestHandoffTool,
)
from swarm.agents.registry import AGENT_REGISTRY


class TestFinishTurnTool:
    def test_tool_name(self):
        tool = FinishTurnTool()
        assert tool.name == FINISH_TURN_TOOL_NAME == "finish_turn"

    def test_args_schema(self):
        tool = FinishTurnTool()
        assert tool.args_schema is FinishTurnInput

    @pytest.mark.asyncio
    async def test_arun_returns_signal_payload(self):
        tool = FinishTurnTool()
        resp = await tool._arun(summary="answered ticket lookup")
        assert resp.success is True
        assert resp.data["signal"] == "finish_turn"
        assert resp.data["summary"] == "answered ticket lookup"
        assert resp.metadata["tool"] == "finish_turn"

    def test_input_rejects_empty_summary(self):
        with pytest.raises(ValueError):
            FinishTurnInput(summary="")

    def test_input_rejects_too_long_summary(self):
        with pytest.raises(ValueError):
            FinishTurnInput(summary="x" * 501)


class TestRequestHandoffTool:
    def test_tool_name(self):
        tool = RequestHandoffTool()
        assert tool.name == REQUEST_HANDOFF_TOOL_NAME == "request_handoff"

    def test_description_lists_valid_agents(self):
        # The Field description is built from AGENT_REGISTRY at import time;
        # spot-check that the four canonical specialists are present.
        desc = RequestHandoffInput.model_fields["target_agent"].description
        for name in AGENT_REGISTRY:
            assert name in desc

    @pytest.mark.asyncio
    async def test_arun_valid_target_returns_signal_payload(self):
        tool = RequestHandoffTool()
        resp = await tool._arun(
            target_agent="sales",
            reason="needs_pricing_data",
            context_summary="user asked about deal value while drafting post",
        )
        assert resp.success is True
        assert resp.data["signal"] == "request_handoff"
        assert resp.data["target_agent"] == "sales"
        assert resp.data["reason"] == "needs_pricing_data"

    @pytest.mark.asyncio
    async def test_arun_unknown_target_returns_error_response(self):
        tool = RequestHandoffTool()
        resp = await tool._arun(
            target_agent="not_an_agent",
            reason="x",
            context_summary="y",
        )
        assert resp.success is False
        assert "Unknown target_agent" in resp.error

    def test_input_rejects_empty_reason(self):
        with pytest.raises(ValueError):
            RequestHandoffInput(
                target_agent="sales",
                reason="",
                context_summary="x",
            )

    def test_input_rejects_empty_context_summary(self):
        with pytest.raises(ValueError):
            RequestHandoffInput(
                target_agent="sales",
                reason="x",
                context_summary="",
            )

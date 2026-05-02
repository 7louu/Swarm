from __future__ import annotations

from typing import Type

from pydantic import BaseModel, Field

from swarm.agents.registry import AGENT_REGISTRY
from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse

FINISH_TURN_TOOL_NAME: str = "finish_turn"
REQUEST_HANDOFF_TOOL_NAME: str = "request_handoff"


class FinishTurnInput(BaseModel):
    summary: str = Field(
        description=(
            "Short one-sentence summary of what was accomplished this turn. "
            "Stored in the agent trail for audit; not shown to the user."
        ),
        min_length=1,
        max_length=500,
    )


class FinishTurnTool(SwarmBaseTool):
    name: str = FINISH_TURN_TOOL_NAME
    description: str = (
        "Call this tool when you have fully answered the user's question and "
        "no further specialist is needed. The tool itself does nothing; calling "
        "it signals the orchestrator to end the turn immediately."
    )
    args_schema: Type[BaseModel] = FinishTurnInput

    async def _arun(self, summary: str) -> ToolResponse:  # type: ignore[override]
        return self._build_success_response(
            data={"signal": "finish_turn", "summary": summary},
        )


class RequestHandoffInput(BaseModel):
    target_agent: str = Field(
        description=(
            "Name of the specialist to hand off to. Must be one of: " + ", ".join(sorted(AGENT_REGISTRY.keys()))
        ),
    )
    reason: str = Field(
        description=(
            "Short machine-friendly code describing why a handoff is needed "
            "(e.g. 'out_of_domain', 'needs_pricing_data', 'needs_timeline')."
        ),
        min_length=1,
        max_length=120,
    )
    context_summary: str = Field(
        description=(
            "What the receiving specialist needs to know: what's been tried, "
            "what the user actually wants, any data already gathered."
        ),
        min_length=1,
        max_length=1000,
    )


class RequestHandoffTool(SwarmBaseTool):
    name: str = REQUEST_HANDOFF_TOOL_NAME
    description: str = (
        "Call this tool when the user's request is outside your domain or "
        "requires a peer specialist's expertise. The tool itself does "
        "nothing; calling it signals the orchestrator to consider routing "
        "to the named target. The orchestrator may still keep you on the "
        "task if it judges the handoff unnecessary."
    )
    args_schema: Type[BaseModel] = RequestHandoffInput

    async def _arun(  # type: ignore[override]
        self,
        target_agent: str,
        reason: str,
        context_summary: str,
    ) -> ToolResponse:
        if target_agent not in AGENT_REGISTRY:
            return self._build_error_response(
                f"Unknown target_agent '{target_agent}'. Valid agents: {', '.join(sorted(AGENT_REGISTRY.keys()))}"
            )
        return self._build_success_response(
            data={
                "signal": "request_handoff",
                "target_agent": target_agent,
                "reason": reason,
                "context_summary": context_summary,
            },
        )

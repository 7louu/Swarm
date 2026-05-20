from typing import Annotated, Optional, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class HandoffContext(TypedDict, total=False):
    reason: str
    summary: str
    from_agent: Optional[str]
    error_class: Optional[str]


class TrailEntry(TypedDict):
    hop: int
    from_agent: Optional[str]
    to_agent: str
    reason: str
    ts: str


def _append_trail(left: Optional[list[TrailEntry]], right: Optional[list[TrailEntry]]) -> list[TrailEntry]:
    return [*(left or []), *(right or [])]


class AgentState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    current_agent: str
    session_id: str
    disabled_agent: Optional[str]

    next_agent: Optional[str]
    handoff_context: Optional[HandoffContext]
    agent_trail: Annotated[list[TrailEntry], _append_trail]
    hop_count: int

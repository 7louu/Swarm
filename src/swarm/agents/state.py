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
    """State passed through every supervisor-graph node.

    Fields:
        messages: Conversation messages. Uses add_messages reducer.
        current_agent: Last node that wrote to the state.
        session_id: Conversation session id, used for logging.
        disabled_agent: Populated by the supervisor when the chosen agent
                       is disabled by feature flag. Read by the UI.
        next_agent: Routing target chosen by the supervisor (or by a
                    specialist via request_handoff). Registry agent name
                    or "FINISH".
        handoff_context: Structured handoff payload (see HandoffContext).
        agent_trail: Per-turn append-only trail of supervisor decisions.
        hop_count: Number of supervisor decisions taken this turn.
                   Bounded by MAX_HOPS.
    """

    messages: Annotated[list[BaseMessage], add_messages]
    current_agent: str
    session_id: str
    disabled_agent: Optional[str]

    next_agent: Optional[str]
    handoff_context: Optional[HandoffContext]
    agent_trail: Annotated[list[TrailEntry], _append_trail]
    hop_count: int

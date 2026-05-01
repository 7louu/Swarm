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
    """State object passed through all StateGraph nodes.

    Stable fields:
        messages: Conversation messages. Uses add_messages reducer so nodes
                 return partial lists that get appended automatically.
        current_agent: Last node that wrote to the state.
        session_id: Conversation session id, used for logging.
        disabled_agent: Populated by router/supervisor when the intended agent
                       was disabled via a feature flag. Read by the disabled-
                       agent UX path to produce an agent-specific "unavailable"
                       message.

    Legacy fields (router/transfer-based graph, removed in PR 5):
        classification: Intent classification result from the Router node.
                       Values: "tech_support" | "sales" | "project_management"
                       | "marketing" | "unknown".
        transfer_requested: Flag set by agent nodes to signal transfer back to
                           the router. When True, the graph loops back through
                           the router for re-classification.
        classification_confidence: Confidence score (0.0-1.0) from router's
                                   classification.
        transfer_count: Number of completed transfers in this conversation
                       turn. Loop guard against infinite router <-> agent
                       cycles.

    Supervisor-architecture fields (added in PR 1, consumed starting PR 2):
        next_agent: Routing target chosen by the supervisor (or by a specialist
                    via request_handoff). One of the registry agent names or
                    "FINISH".
        handoff_context: Structured handoff payload (see HandoffContext).
        agent_trail: Per-turn append-only trail of supervisor decisions, used
                     by the frontend to render the collaboration accordion.
        hop_count: Number of supervisor decisions taken this turn. Bounded by
                   MAX_HOPS. Replaces transfer_count once PR 5 lands.
    """

    # Stable
    messages: Annotated[list[BaseMessage], add_messages]
    current_agent: str
    session_id: str
    disabled_agent: Optional[str]

    # Legacy (router/transfer graph) - removed in PR 5
    classification: str
    transfer_requested: bool
    classification_confidence: float
    transfer_count: int

    # New (supervisor graph) - dormant until PR 2
    next_agent: Optional[str]
    handoff_context: Optional[HandoffContext]
    agent_trail: Annotated[list[TrailEntry], _append_trail]
    hop_count: int

from typing import TypedDict

from langchain_core.messages import BaseMessage


class AgentState(TypedDict):
    """State object passed through all StateGraph nodes.

    Fields:
        classification: Intent classification result from the Router node.
                       Values: "tech_support" | "sales" | "project_management" | "unknown"
        transfer_requested: Flag set by agent nodes to signal transfer back to router.
                           When True, graph loops back through router for re-classification.
        classification_confidence: Confidence score (0.0-1.0) from router's classification.
        transfer_count: Number of completed transfers in this conversation turn.
                       Used as a loop guard to prevent infinite router <-> agent cycles.

    """

    messages: list[BaseMessage]
    current_agent: str
    classification: str
    session_id: str
    transfer_requested: bool
    classification_confidence: float
    transfer_count: int

from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """State object passed through all StateGraph nodes.

    Fields:
        messages: Conversation messages. Uses add_messages reducer so nodes
                 return partial lists that get appended automatically.
        classification: Intent classification result from the Router node.
                       Values: "tech_support" | "sales" | "project_management" | "unknown"
        transfer_requested: Flag set by agent nodes to signal transfer back to router.
                           When True, graph loops back through router for re-classification.
        classification_confidence: Confidence score (0.0-1.0) from router's classification.
        transfer_count: Number of completed transfers in this conversation turn.
                       Used as a loop guard to prevent infinite router <-> agent cycles.

    """

    messages: Annotated[list[BaseMessage], add_messages]
    current_agent: str
    classification: str
    session_id: str
    transfer_requested: bool
    classification_confidence: float
    transfer_count: int

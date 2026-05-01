import logging
from typing import Literal

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from swarm.agents.marketing_agent import marketing_agent_node
from swarm.agents.project_manager_agent import project_manager_agent_node
from swarm.agents.registry import AGENT_REGISTRY, FINISH
from swarm.agents.router_agent import router_agent_node
from swarm.agents.sales_agent import sales_agent_node
from swarm.agents.state import AgentState
from swarm.agents.supervisor import supervisor_node
from swarm.agents.tech_support_agent import tech_support_agent_node

MAX_TRANSFERS = 3
_CLASSIFICATION_TO_AGENT_NAME: dict[str, str] = {
    "project_management": "project_manager",
}

DISABLED_AGENT_MESSAGES: dict[str, str] = {
    "tech_support": (
        "The tech support agent is currently unavailable. Please try again later or contact our team directly."
    ),
    "sales": ("The sales agent is currently unavailable. Please try again later or contact our team directly."),
    "project_management": (
        "The project management agent is currently unavailable. Please try again later or contact our team directly."
    ),
    "marketing": ("The marketing agent is currently unavailable. Please try again later or contact our team directly."),
}


async def unknown_handler_node(state: AgentState, config: RunnableConfig) -> dict:
    session_id = state.get("session_id", "unknown")
    disabled_agent = state.get("disabled_agent")

    if disabled_agent:
        logging.info(
            "Unknown handler: agent disabled by flag",
            extra={"session_id": session_id, "disabled_agent": disabled_agent},
        )
        message = DISABLED_AGENT_MESSAGES.get(
            disabled_agent,
            "That agent is currently unavailable. Please try again later.",
        )
        true_agent_name = _CLASSIFICATION_TO_AGENT_NAME.get(disabled_agent, disabled_agent)
        return {
            "messages": [
                AIMessage(
                    content=message,
                    additional_kwargs={"disabled_agent": true_agent_name},
                )
            ],
            "current_agent": "unknown_handler",
            "disabled_agent": None,
        }

    logging.warning(
        "Unknown handler invoked: classification outside valid categories",
        extra={"session_id": session_id, "current_agent": "unknown_handler"},
    )

    return {
        "messages": [
            AIMessage(
                content=(
                    "I couldn't tell which assistant should handle that. "
                    "I can help with:\n"
                    "- Tech support (bugs, errors, deployments, infrastructure)\n"
                    "- Sales (pricing, plans, demos, product info)\n"
                    "- Project management (tasks, deadlines, sprints, status)\n"
                    "- Marketing (LinkedIn posts, content, campaigns)\n\n"
                    "Could you rephrase your question with a bit more detail about what you need?"
                )
            )
        ],
        "current_agent": "unknown_handler",
    }


def route_from_classification(state: AgentState) -> str:
    classification = state.get("classification", "unknown")
    session_id = state.get("session_id", "unknown")

    routing_map = {
        "tech_support": "tech_support",
        "sales": "sales",
        "project_management": "project_manager",
        "marketing": "marketing",
        "unknown": "unknown_handler",
    }

    route = routing_map.get(classification, "unknown_handler")

    logging.info(
        "Router -> %s: classification=%s",
        route,
        classification,
        extra={"session_id": session_id},
    )

    return route


def should_transfer(state: AgentState) -> Literal["router", "END"]:
    session_id = state.get("session_id", "unknown")
    transfer_requested = state.get("transfer_requested", False)
    transfer_count = state.get("transfer_count", 0)

    if transfer_requested:
        if transfer_count >= MAX_TRANSFERS:
            logging.warning(
                "Transfer blocked: max transfers (%d) reached, forcing END",
                MAX_TRANSFERS,
                extra={"session_id": session_id, "transfer_count": transfer_count},
            )
            return END

        logging.info(
            "Transfer requested by %s -> router",
            state.get("current_agent", "unknown"),
            extra={"session_id": session_id, "transfer_count": transfer_count},
        )
        return "router"

    logging.debug(
        "No transfer requested by %s -> END",
        state.get("current_agent", "unknown"),
        extra={"session_id": session_id},
    )
    return END


def build_agent_graph() -> CompiledStateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("router", router_agent_node)
    graph.add_node("tech_support", tech_support_agent_node)
    graph.add_node("sales", sales_agent_node)
    graph.add_node("project_manager", project_manager_agent_node)
    graph.add_node("marketing", marketing_agent_node)
    graph.add_node("unknown_handler", unknown_handler_node)

    graph.set_entry_point("router")

    graph.add_conditional_edges(
        "router",
        route_from_classification,
        {
            "tech_support": "tech_support",
            "sales": "sales",
            "project_manager": "project_manager",
            "marketing": "marketing",
            "unknown_handler": "unknown_handler",
        },
    )

    for agent_name in ["tech_support", "sales", "project_manager", "marketing"]:
        graph.add_conditional_edges(
            agent_name,
            should_transfer,
            {"router": "router", END: END},
        )

    graph.add_edge("unknown_handler", END)

    compiled_graph = graph.compile()

    logging.info("StateGraph compiled successfully")

    return compiled_graph


def route_from_supervisor(state: AgentState) -> str:
    session_id = state.get("session_id", "unknown")
    next_agent = state.get("next_agent")

    if next_agent in AGENT_REGISTRY:
        logging.info(
            "Supervisor -> %s",
            next_agent,
            extra={"session_id": session_id},
        )
        return next_agent

    # FINISH, "unknown", None, or anything unexpected -> END.
    if next_agent not in (FINISH, None, "unknown"):
        logging.warning(
            "Supervisor produced unexpected next_agent=%r; routing to END",
            next_agent,
            extra={"session_id": session_id},
        )
    return END


def build_supervisor_graph() -> CompiledStateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("supervisor", supervisor_node)
    # Specialists may go to either the supervisor (default handback /
    # request_handoff / error / timeout) or END (finish_turn fast-path).
    specialist_destinations = ("supervisor", END)
    graph.add_node("tech_support", tech_support_agent_node, destinations=specialist_destinations)
    graph.add_node("sales", sales_agent_node, destinations=specialist_destinations)
    graph.add_node("project_manager", project_manager_agent_node, destinations=specialist_destinations)
    graph.add_node("marketing", marketing_agent_node, destinations=specialist_destinations)

    graph.set_entry_point("supervisor")

    graph.add_conditional_edges(
        "supervisor",
        route_from_supervisor,
        {
            "tech_support": "tech_support",
            "sales": "sales",
            "project_manager": "project_manager",
            "marketing": "marketing",
            END: END,
        },
    )

    # No static specialist edges: each specialist returns Command(goto=...)
    # which LangGraph follows at runtime.

    compiled_graph = graph.compile()
    logging.info("Supervisor StateGraph compiled successfully")
    return compiled_graph

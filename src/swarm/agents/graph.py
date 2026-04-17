import logging
from typing import Literal

from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from swarm.agents.agent_nodes import (
    project_manager_agent_node,
    sales_agent_node,
    tech_support_agent_node,
    unknown_handler_node,
)
from swarm.agents.router_agent import router_agent_node
from swarm.agents.state import AgentState

MAX_TRANSFERS = 3


def route_from_classification(state: AgentState) -> str:
    classification = state.get("classification", "unknown")
    session_id = state.get("session_id", "unknown")

    routing_map = {
        "tech_support": "tech_support",
        "sales": "sales",
        "project_management": "project_manager",
        "unknown": "unknown_handler",
    }

    route = routing_map.get(classification, "unknown_handler")

    logging.info(
        f"Router → {route}: classification={classification}",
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
                f"Transfer blocked: max transfers ({MAX_TRANSFERS}) reached, forcing END",
                extra={"session_id": session_id, "transfer_count": transfer_count},
            )
            return END

        logging.info(
            f"Transfer requested by {state.get('current_agent', 'unknown')} -> router",
            extra={"session_id": session_id, "transfer_count": transfer_count},
        )
        return "router"

    logging.debug(
        f"No transfer requested by {state.get('current_agent', 'unknown')} -> END",
        extra={"session_id": session_id},
    )
    return END


def build_agent_graph() -> CompiledStateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("router", router_agent_node)
    graph.add_node("tech_support", tech_support_agent_node)
    graph.add_node("sales", sales_agent_node)
    graph.add_node("project_manager", project_manager_agent_node)
    graph.add_node("unknown_handler", unknown_handler_node)

    graph.set_entry_point("router")

    graph.add_conditional_edges(
        "router",
        route_from_classification,
        {
            "tech_support": "tech_support",
            "sales": "sales",
            "project_manager": "project_manager",
            "unknown_handler": "unknown_handler",
        },
    )

    for agent_name in ["tech_support", "sales", "project_manager"]:
        graph.add_conditional_edges(
            agent_name,
            should_transfer,
            {"router": "router", END: END},
        )

    graph.add_edge("unknown_handler", END)

    compiled_graph = graph.compile()

    logging.info("StateGraph compiled successfully")

    return compiled_graph

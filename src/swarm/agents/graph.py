import logging

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph

from swarm.agents.marketing_agent import marketing_agent_node
from swarm.agents.project_manager_agent import project_manager_agent_node
from swarm.agents.registry import AGENT_REGISTRY, FINISH
from swarm.agents.sales_agent import sales_agent_node
from swarm.agents.state import AgentState
from swarm.agents.supervisor import supervisor_node
from swarm.agents.tech_support_agent import tech_support_agent_node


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

    if next_agent not in (FINISH, None, "unknown"):
        logging.warning(
            "Supervisor produced unexpected next_agent=%r; routing to END",
            next_agent,
            extra={"session_id": session_id},
        )
    return END


def build_supervisor_graph(checkpointer: BaseCheckpointSaver | None = None) -> CompiledStateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("supervisor", supervisor_node)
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

    compiled_graph = graph.compile(checkpointer=checkpointer)
    logging.info(
        "Supervisor StateGraph compiled successfully (checkpointer=%s)",
        "enabled" if checkpointer is not None else "disabled",
    )
    return compiled_graph

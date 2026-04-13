"""
These are placeholder implementations that will be replaced by full agent logic
in Ticket E.
"""

import logging

from langchain_core.messages import AIMessage

from swarm.agents.state import AgentState


async def tech_support_agent_node(state: AgentState, config: dict) -> dict:
    session_id = state["session_id"]

    try:
        logging.info(
            "Tech support agent node: start (stub)",
            extra={"session_id": session_id},
        )

        placeholder = AIMessage(content="[Tech support agent - not yet implemented (Ticket E1)]")
        state["messages"].append(placeholder)
        state["current_agent"] = "tech_support"

        logging.info(
            f"Tech support agent node: exit, transfer_requested={state.get('transfer_requested', False)} (stub)",
            extra={"session_id": session_id},
        )

        return state

    except Exception as e:
        logging.exception(
            f"Tech support agent node error: {type(e).__name__}: {str(e)}",
            extra={"session_id": session_id},
        )

        error_msg = f"[Tech Support Error: {type(e).__name__}. Please try again.]"
        state["messages"].append(AIMessage(content=error_msg))

        if state["current_agent"] != "router":
            state["transfer_requested"] = True

        return state


async def sales_agent_node(state: AgentState, config: dict) -> dict:
    session_id = state["session_id"]

    try:
        logging.info(
            "Sales agent node: start (stub)",
            extra={"session_id": session_id},
        )

        placeholder = AIMessage(
            content="[Sales agent - not yet implemented (Ticket E2). "
            "Supporting sales LoRA adapter + content generation when E2 is ready.]"
        )
        state["messages"].append(placeholder)
        state["current_agent"] = "sales"

        logging.info(
            f"Sales agent node: exit, transfer_requested={state.get('transfer_requested', False)} (stub)",
            extra={"session_id": session_id},
        )

        return state

    except Exception as e:
        logging.exception(
            f"Sales agent node error: {type(e).__name__}: {str(e)}",
            extra={"session_id": session_id},
        )

        error_msg = f"[Sales Error: {type(e).__name__}. Please try again.]"
        state["messages"].append(AIMessage(content=error_msg))

        if state["current_agent"] != "router":
            state["transfer_requested"] = True

        return state


async def project_manager_agent_node(state: AgentState, config: dict) -> dict:
    session_id = state["session_id"]

    try:
        logging.info(
            "Project manager agent node: start (stub)",
            extra={"session_id": session_id},
        )

        placeholder = AIMessage(content="[Project manager agent - not yet implemented (Ticket E3)]")
        state["messages"].append(placeholder)
        state["current_agent"] = "project_manager"

        logging.info(
            f"Project manager agent node: exit, transfer_requested={state.get('transfer_requested', False)} (stub)",
            extra={"session_id": session_id},
        )

        return state

    except Exception as e:
        logging.exception(
            f"Project manager agent node error: {type(e).__name__}: {str(e)}",
            extra={"session_id": session_id},
        )

        error_msg = f"[Project Manager Error: {type(e).__name__}. Please try again.]"
        state["messages"].append(AIMessage(content=error_msg))

        if state["current_agent"] != "router":
            state["transfer_requested"] = True

        return state


async def unknown_handler_node(state: AgentState, config: dict) -> dict:
    session_id = state["session_id"]

    logging.warning(
        "Unknown handler invoked: classification outside valid categories",
        extra={"session_id": session_id},
    )

    msg = "I'm not sure how to help with that. Please try rephrasing your question or contact our support team."
    state["messages"].append(AIMessage(content=msg))
    state["current_agent"] = "unknown_handler"

    return state

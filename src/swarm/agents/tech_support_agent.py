from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from swarm.agents.agent_utils import execute_agent_node
from swarm.agents.state import AgentState


async def tech_support_agent_node(state: AgentState, config: RunnableConfig) -> dict | Command:
    return await execute_agent_node(
        state=state,
        config=config,
        agent_name="tech_support",
        domain="support",
        prompt_template_name="tech_support",
        context_builder_method="build_tech_support_context",
        tool_getter_method="get_tech_support_tools",
    )

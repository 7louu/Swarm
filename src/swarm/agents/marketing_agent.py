from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from swarm.agents.agent_utils import execute_agent_node
from swarm.agents.state import AgentState


async def marketing_agent_node(state: AgentState, config: RunnableConfig) -> dict | Command:
    return await execute_agent_node(
        state=state,
        config=config,
        agent_name="marketing",
        domain="marketing",
        prompt_template_name="marketing",
        context_builder_method="build_marketing_context",
        tool_getter_method="get_marketing_tools",
    )

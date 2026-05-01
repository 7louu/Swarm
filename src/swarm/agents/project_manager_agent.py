from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from swarm.agents.agent_utils import execute_agent_node
from swarm.agents.state import AgentState


async def project_manager_agent_node(state: AgentState, config: RunnableConfig) -> dict | Command:
    return await execute_agent_node(
        state=state,
        config=config,
        agent_name="project_manager",
        domain="projects",
        prompt_template_name="project_manager",
        context_builder_method="build_project_manager_context",
        tool_getter_method="get_pm_tools",
    )

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentSpec:
    name: str
    display_name: str
    feature_flag: str
    domain: str
    prompt_template: str
    tool_getter_method: str
    context_builder_method: str
    classification_aliases: tuple[str, ...] = ()


AGENT_REGISTRY: dict[str, AgentSpec] = {
    "tech_support": AgentSpec(
        name="tech_support",
        display_name="Tech Support",
        feature_flag="agent_tech_support",
        domain="support",
        prompt_template="tech_support",
        tool_getter_method="get_tech_support_tools",
        context_builder_method="build_tech_support_context",
    ),
    "sales": AgentSpec(
        name="sales",
        display_name="Sales",
        feature_flag="agent_sales",
        domain="sales",
        prompt_template="sales",
        tool_getter_method="get_sales_tools",
        context_builder_method="build_sales_context",
    ),
    "project_manager": AgentSpec(
        name="project_manager",
        display_name="Project Manager",
        feature_flag="agent_project_manager",
        domain="projects",
        prompt_template="project_manager",
        tool_getter_method="get_pm_tools",
        context_builder_method="build_project_manager_context",
        classification_aliases=("project_management",),
    ),
    "marketing": AgentSpec(
        name="marketing",
        display_name="Marketing",
        feature_flag="agent_marketing",
        domain="marketing",
        prompt_template="marketing",
        tool_getter_method="get_marketing_tools",
        context_builder_method="build_marketing_context",
    ),
}


# Sentinel value used by the supervisor to signal "no further specialist
# needed; route to END and emit the final message". Kept here so PR 2 doesn't
# re-define it elsewhere.
FINISH: str = "FINISH"


def resolve_agent_name(label: str) -> str | None:
    if label in AGENT_REGISTRY:
        return label
    for spec in AGENT_REGISTRY.values():
        if label in spec.classification_aliases:
            return spec.name
    return None


def get_display_name(name: str) -> str:
    spec = AGENT_REGISTRY.get(name)
    return spec.display_name if spec is not None else name

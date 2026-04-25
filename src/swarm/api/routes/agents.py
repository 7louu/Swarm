from fastapi import APIRouter, Depends, Request

from swarm.agents.agent_profiles import AGENT_PROFILES
from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.agents import (
    AgentProfileListResponse,
    AgentProfileResponse,
    AgentToolDescription,
)
from swarm.api.services.feature_flags import (
    CLASSIFICATION_TO_FLAG,
    FeatureFlagService,
)
from swarm.database.models.user import User

router = APIRouter()


@router.get("/agents/profiles", response_model=AgentProfileListResponse)
async def list_agent_profiles(
    request: Request,
    _current_user: User = Depends(get_current_user),
) -> AgentProfileListResponse:
    tool_registry = request.app.state.tool_registry
    service: FeatureFlagService | None = getattr(request.app.state, "feature_flag_service", None)
    flag_state: dict[str, bool] = {}
    if service is not None:
        try:
            flag_state = await service.get_all()
        except Exception:  # noqa: BLE001 - flags must never block the UI
            flag_state = {}

    agents: list[AgentProfileResponse] = []
    for profile in AGENT_PROFILES:
        describe = getattr(tool_registry, profile.tool_getter)
        tools = [AgentToolDescription(**t) for t in describe()]
        flag_key = CLASSIFICATION_TO_FLAG.get(profile.name)
        enabled = flag_state.get(flag_key, True) if flag_key else True
        agents.append(
            AgentProfileResponse(
                name=profile.name,
                first_name=profile.first_name,
                role=profile.role,
                accent_hex=profile.accent_hex,
                domain=profile.domain,
                capabilities=list(profile.capabilities),
                example_tasks=list(profile.example_tasks),
                sample_prompts=list(profile.sample_prompts),
                tools=tools,
                enabled=enabled,
            )
        )
    return AgentProfileListResponse(agents=agents)

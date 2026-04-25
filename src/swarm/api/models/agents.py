from pydantic import BaseModel


class AgentToolDescription(BaseModel):
    name: str
    description: str


class AgentProfileResponse(BaseModel):
    name: str
    first_name: str
    role: str
    accent_hex: str
    domain: str
    capabilities: list[str]
    example_tasks: list[str]
    sample_prompts: list[str]
    tools: list[AgentToolDescription]
    enabled: bool = True


class AgentProfileListResponse(BaseModel):
    agents: list[AgentProfileResponse]

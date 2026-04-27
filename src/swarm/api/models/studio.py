import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from swarm.database.models.user_agent_preference import TonePreset


class AgentPreferenceResponse(BaseModel):
    agent_name: str
    tone_preset: Optional[TonePreset] = None
    custom_instructions: Optional[str] = None
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class UpdateAgentPreferenceRequest(BaseModel):
    tone_preset: Optional[TonePreset] = None
    custom_instructions: Optional[str] = Field(default=None, max_length=500)

    @field_validator("tone_preset", mode="before")
    @classmethod
    def allow_null_tone(cls, v: object) -> object:
        if v == "" or v is None:
            return None
        return v


class AgentPreferenceListResponse(BaseModel):
    preferences: list[AgentPreferenceResponse]


_TRIGGER_PATTERN = r"^[a-z0-9][a-z0-9\-]*$"


class UserSkillResponse(BaseModel):
    id: uuid.UUID
    trigger: str
    title: str
    content: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CreateSkillRequest(BaseModel):
    trigger: str = Field(min_length=1, max_length=32, pattern=_TRIGGER_PATTERN)
    title: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=1, max_length=1000)


class UpdateSkillRequest(BaseModel):
    trigger: Optional[str] = Field(default=None, min_length=1, max_length=32, pattern=_TRIGGER_PATTERN)
    title: Optional[str] = Field(default=None, min_length=1, max_length=100)
    content: Optional[str] = Field(default=None, min_length=1, max_length=1000)


class SkillListResponse(BaseModel):
    skills: list[UserSkillResponse]
    total: int

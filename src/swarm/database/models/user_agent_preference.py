import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import UniqueConstraint, text
from sqlmodel import Field, SQLModel


class TonePreset(str, Enum):
    FORMAL = "formal"
    CASUAL = "casual"
    CONCISE = "concise"
    DETAILED = "detailed"


ALLOWED_AGENT_NAMES = frozenset({"tech_support", "sales", "project_manager", "marketing"})


class UserAgentPreference(SQLModel, table=True):
    __tablename__ = "user_agent_preference"
    __table_args__ = (UniqueConstraint("user_id", "agent_name", name="uq_user_agent"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="user_account.id", index=True)
    agent_name: str = Field(max_length=32)
    tone_preset: Optional[TonePreset] = Field(default=None)
    custom_instructions: Optional[str] = Field(default=None, max_length=500)

    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

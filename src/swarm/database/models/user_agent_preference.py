import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import CheckConstraint, Column, UniqueConstraint, text
from sqlalchemy import Enum as SAEnum
from sqlmodel import Field, SQLModel


class TonePreset(str, Enum):
    FORMAL = "formal"
    CASUAL = "casual"
    CONCISE = "concise"
    DETAILED = "detailed"


ALLOWED_AGENT_NAMES = frozenset({"tech_support", "sales", "project_manager", "marketing"})


class UserAgentPreference(SQLModel, table=True):
    __tablename__ = "user_agent_preference"
    __table_args__ = (
        UniqueConstraint("user_id", "agent_name", name="uq_user_agent"),
        CheckConstraint(
            "agent_name IN ('tech_support', 'sales', 'project_manager', 'marketing')",
            name="ck_user_agent_preference_agent_name",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="user_account.id", index=True)
    agent_name: str = Field(max_length=32)
    tone_preset: Optional[TonePreset] = Field(
        default=None,
        sa_column=Column(
            SAEnum(
                TonePreset,
                name="tonepreset",
                values_callable=lambda enum_cls: [e.value for e in enum_cls],
            ),
            nullable=True,
        ),
    )
    custom_instructions: Optional[str] = Field(default=None, max_length=500)

    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

import uuid
from datetime import datetime, timezone

from sqlalchemy import UniqueConstraint, text
from sqlmodel import Field, SQLModel


class UserSkill(SQLModel, table=True):
    __tablename__ = "user_skill"
    __table_args__ = (UniqueConstraint("user_id", "trigger", name="uq_user_skill_trigger"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="user_account.id", index=True)
    trigger: str = Field(max_length=32)
    title: str = Field(max_length=100)
    content: str = Field(max_length=1000)

    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

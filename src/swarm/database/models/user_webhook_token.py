import secrets
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, ForeignKey, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def _generate_slug() -> str:
    return secrets.token_hex(16)


class UserWebhookToken(SQLModel, table=True):
    __tablename__ = "user_webhook_token"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(
        sa_column=Column(
            ForeignKey("user_account.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    slug: str = Field(default_factory=_generate_slug, unique=True, index=True, max_length=64)
    label: str
    action: str = Field(default="content_generation")
    payload_template: Optional[dict] = Field(default=None, sa_column=Column(JSONB, nullable=True))
    enabled: bool = Field(default=True)
    last_triggered_at: Optional[datetime] = Field(default=None, sa_column_kwargs={"nullable": True})
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

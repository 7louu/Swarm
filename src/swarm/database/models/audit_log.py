import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Column, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_log"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    actor_id: Optional[uuid.UUID] = Field(default=None, foreign_key="user_account.id", index=True)
    action: str = Field(index=True)
    entity_type: Optional[str] = Field(default=None, index=True)
    entity_id: Optional[uuid.UUID] = Field(default=None)
    audit_metadata: dict = Field(sa_column=Column(JSONB, default=dict))
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")}, index=True)

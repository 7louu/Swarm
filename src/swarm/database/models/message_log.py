import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import text
from sqlmodel import Field, SQLModel


class MessageLog(SQLModel, table=True):
    __tablename__ = "message_log"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    session_id: str = Field(index=True)
    user_id: Optional[uuid.UUID] = Field(default=None, foreign_key="user_account.id", index=True)
    agent: str = Field(index=True)
    role: str = Field(index=True)
    content_length: int = Field(default=0)
    latency_ms: Optional[int] = Field(default=None)
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")}, index=True)

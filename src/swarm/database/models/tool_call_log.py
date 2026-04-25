import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import text
from sqlmodel import Field, SQLModel


class ToolCallLog(SQLModel, table=True):
    __tablename__ = "tool_call_log"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    session_id: str = Field(index=True)
    user_id: Optional[uuid.UUID] = Field(default=None, foreign_key="user_account.id", index=True)
    agent: str = Field(index=True)
    tool_name: str = Field(index=True)
    latency_ms: int = Field(default=0)
    success: bool = Field(default=True, index=True)
    error_message: Optional[str] = Field(default=None)
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")}, index=True)

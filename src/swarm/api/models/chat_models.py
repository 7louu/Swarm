from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=100)


class RenameSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)


class PendingInterrupt(BaseModel):
    question: str
    hop: Optional[int] = None


class ChatSessionResponse(BaseModel):
    session_id: str
    created_at: datetime
    title: Optional[str] = None


class ChatSessionListResponse(BaseModel):
    sessions: list[ChatSessionResponse]


class ChatHistoryMessage(BaseModel):
    type: Literal["user", "assistant"]
    content: str
    timestamp: Optional[datetime] = None
    agent_name: Optional[str] = None
    disabled_agent: Optional[str] = None
    trail: Optional[list[dict]] = None
    tool_calls: Optional[list[dict]] = None


class ChatHistoryResponse(BaseModel):
    session_id: str
    messages: list[ChatHistoryMessage]
    current_agent: Optional[str] = None
    pending_interrupt: Optional[PendingInterrupt] = None

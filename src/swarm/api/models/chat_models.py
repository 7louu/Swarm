from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=100)


class RenameSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)


class ChatMessageRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=4000)


class ResumeRequest(BaseModel):
    session_id: str
    user_response: str = Field(min_length=1, max_length=4000)


class PendingInterrupt(BaseModel):
    question: str
    hop: Optional[int] = None


class ChatErrorPayload(BaseModel):
    code: str
    message: str
    retriable: bool = True


class ChatErrorResponse(BaseModel):
    ok: bool = False
    error: ChatErrorPayload


class ChatMessageResponse(BaseModel):
    agent_name: str
    content: str
    session_id: str
    timestamp: datetime
    transfer_occurred: bool
    session_title: Optional[str] = None
    disabled_agent: Optional[str] = None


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


class ChatHistoryResponse(BaseModel):
    session_id: str
    messages: list[ChatHistoryMessage]
    current_agent: Optional[str] = None
    pending_interrupt: Optional[PendingInterrupt] = None

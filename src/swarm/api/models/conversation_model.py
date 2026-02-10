from pydantic import BaseModel
from typing import Optional, Dict
from datetime import datetime
from swarm.api.models.contact_model import Sender

class BrowserInfo(BaseModel):
    device_name: Optional[str] = None
    browser_name: Optional[str] = None
    platform_name: Optional[str] = None
    browser_version: Optional[str] = None
    platform_version: Optional[str] = None

class ContactInbox(BaseModel):
    id: int
    contact_id: int
    inbox_id: int
    source_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    hmac_verified: Optional[bool] = None
    pubsub_token: Optional[str] = None

class MessageContactInbox(BaseModel):
    source_id: Optional[str] = None

class MessageConversation(BaseModel):
    assignee_id: Optional[int] = None
    unread_count: Optional[int] = None
    last_activity_at: Optional[int] = None
    contact_inbox: Optional[MessageContactInbox] = None

class Messages(BaseModel):
    id: int
    content: Optional[str] = None
    account_id: int
    inbox_id: int
    conversation_id: int
    message_type: int
    created_at: int
    updated_at: Optional[datetime] = None
    private: Optional[bool] = None
    status: Optional[str] = None
    source_id: Optional[str] = None
    content_type: Optional[str] = None
    content_attributes: Optional[Dict[str, Optional[str]]] = None
    sender_type: Optional[str] = None
    sender_id: Optional[int] = None
    external_source_ids: Optional[Dict[str, Optional[str]]] = None
    additional_attributes: Optional[Dict[str, Optional[str]]] = None
    processed_message_content: str
    sentiment: Optional[Dict[str, Optional[str]]] = None
    conversation: Optional[MessageConversation] = None


class ConversationAdditionalAttributes(BaseModel):
    browser_info: Optional[BrowserInfo] = None
    referer: Optional[str] = None
    initiated_at: Optional[Dict[str, str]] = None
    browser_language: Optional[str] = None

class ConversationModel(BaseModel):
    additional_attributes: Optional[ConversationAdditionalAttributes] = None
    can_reply: Optional[bool] = None
    channel: Optional[str] = None
    contact_inbox: Optional[ContactInbox] = None
    id: int
    inbox_id: Optional[int] = None
    assignee_id: Optional[int] = None
    unread_count: Optional[int] = None
    last_activity_at: Optional[datetime] = None


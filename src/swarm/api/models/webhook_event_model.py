from enum import Enum
from typing import Dict, Optional

from pydantic import BaseModel

from swarm.api.models.contact_model import Account, Sender
from swarm.api.models.conversation_model import ConversationModel


class MessageType(str, Enum):
    incoming = "incoming"
    outgoing = "outgoing"
    private_note = "private_note"
    template = "template"


class ContentType(str, Enum):
    text = "text"
    input_select = "input_select"
    cards = "cards"
    form = "form"


class ChatwootWebhookPayload(BaseModel):
    account: Account
    additional_attributes: Optional[Dict[str, Optional[str]]] = None
    content_attributes: Optional[Dict[str, Optional[str]]] = None
    content_type: ContentType = ContentType.text
    conversation: ConversationModel
    content: Optional[str] = None
    event: str
    id: int
    created_at: str
    message_type: MessageType
    source_id: Optional[str] = None
    sender: Optional[Sender] = None
    toggle_typing_status: Optional[str] = None

from pydantic import BaseModel
from swarm.api.models.contact_model import Sender, Contact
from swarm.api.models.conversation_model import ConversationModel
from enum import Enum
from typing import Optional, Dict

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

class Account(BaseModel):
    id: str
    name: str

class ChatwootWebhookPayload(BaseModel):
    event: str
    id: str
    content: Optional[str] = None
    created_at: str
    message_type: MessageType
    content_type: ContentType.text
    content_attributes: Dict[str, Optional[str]]
    source_id: Optional[str]
    sender: Optional[Sender]
    contact: Optional[Contact]
    conversation: ConversationModel
    account: Account
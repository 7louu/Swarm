from typing import Optional

from pydantic import BaseModel


class TelegramChat(BaseModel):
    id: int


class TelegramMessage(BaseModel):
    message_id: int
    chat: TelegramChat
    text: Optional[str] = None


class TelegramCallbackQuery(BaseModel):
    id: str
    data: Optional[str] = None
    message: Optional[TelegramMessage] = None


class TelegramWebhookPayload(BaseModel):
    callback_query: Optional[TelegramCallbackQuery] = None
    message: Optional[TelegramMessage] = None

from pydantic import BaseModel
from typing import Optional

class BrowserInfo(BaseModel):
    device_name: Optional[str] = None
    browser_name: Optional[str] = None
    browser_version: Optional[str] = None
    platform_name: Optional[str] = None
    platform_version: Optional[str] = None

class ConversationAdditionalAttributes(BaseModel):
    browser: Optional[BrowserInfo] = None
    referer: Optional[str] = None
    initiated_at: Optional[str] = None

class ConversationModel(BaseModel):
    display_id: str
    additional_attributes: Optional[ConversationAdditionalAttributes] = None
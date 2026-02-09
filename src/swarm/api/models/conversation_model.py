from pydantic import BaseModel
from swarm.api.models.contact_model import MessageModel

class BrowserInfo(BaseModel):
    device_name: str
    browser_name: str
    browser_version: str
    platform_name: str
    platform_version: str

class ConversationAdditionalAttributes(BaseModel):
    browser: BrowserInfo
    referer: str
    initiated_at: str

class ConversationModel(BaseModel):
    display_id: str
    additonal_attributes: ConversationAdditionalAttributes
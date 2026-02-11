from pydantic import BaseModel
from datetime import datetime
from dataclasses import dataclass
from typing import Optional

class CommunicationStyle(BaseModel):
    tone: str
    rule: str
    message_length: str
    validation: str
    mirroring: str

@dataclass
class PromptContext(BaseModel):
    agent_name: str
    current_date: datetime

@dataclass
class SalesContext(PromptContext):
    persona: str
    company_name: str
    communication_style: CommunicationStyle
    platform: str
    product_name: Optional[str] = None
    target_audience: str
    unique_selling_points: str
    sector: str
    structure: str
    max_words: int


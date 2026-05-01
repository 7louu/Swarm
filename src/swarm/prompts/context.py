from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class CommunicationStyle:
    tone: str = None
    rule: Optional[str] = None
    message_length: Optional[str] = None
    validation: Optional[str] = None
    mirroring: Optional[str] = None


@dataclass
class ProspectInformation:
    # let's leave them optional for now until further studies
    name: Optional[str] = None
    company: Optional[str] = None
    role: Optional[str] = None
    industry: Optional[str] = None
    signal: Optional[str] = None


@dataclass
class PromptContext:
    agent_name: str = None
    current_date: Optional[datetime] = (
        None  # let's keep it Optional for now until agents need awareness of the current date
    )
    knowledge_base: str = ""
    custom_instructions: str = ""


@dataclass
class SalesContext(PromptContext):
    persona: str = None
    company_name: str = None
    communication_style: CommunicationStyle = None
    platform: str = None
    product_name: str = None
    target_audience: str = None
    unique_selling_points: str = None
    sector: str = None
    prospect: Optional[ProspectInformation] = None


@dataclass
class RouterContext(PromptContext):
    user_message: str = ""
    conversation_summary: str = ""


@dataclass
class SupervisorContext(PromptContext):
    user_message: str = ""
    conversation_summary: str = ""
    agent_trail_summary: str = ""
    last_specialist_excerpt: str = ""
    hop_count: int = 0
    # Set when the most recent specialist either called `request_handoff`,
    # raised an exception, or timed out. Rendered into the prompt as an
    # advisory hint; the supervisor still has final say.
    pending_handoff_summary: str = "(none)"


@dataclass
class TechSupportContext(PromptContext):
    pass


@dataclass
class ProjectManagerContext(PromptContext):
    pass


@dataclass
class MarketingContext(PromptContext):
    brand_voice: str = ""
    content_pillars: str = ""
    platform: str = "LinkedIn"
    target_audience: str = ""
    posting_guidelines: str = ""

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

    @classmethod
    def from_defaults(cls) -> "SalesContext":
        return cls(
            agent_name="Eva Marchal",
            persona="Chief Operation Officer at Ask Innovation.",
            company_name="Ask Innovation",
            communication_style=CommunicationStyle(
                tone="Professional and friendly but relaxed.",
                rule="Always provide value in your responses and avoid being pushy.",
                message_length="Keep messages concise and to the point, ideally between 3-5 sentences.",
                validation=(
                    'Use phrases like "That\'s a tough spot to be in," "I see exactly what you mean,"'
                    ' or "That makes total sense." to show empathy and understanding.'
                ),
                mirroring="Adapt your communication style to match the prospect's tone and language.",
            ),
            platform=" ".join(["- Email\n", "- LinkedIn\n", "- WhatsApp\n", "- Chatwoot\n"]),
            product_name="",
            target_audience="",
            unique_selling_points="",
            sector="",
            prospect=ProspectInformation(name="", company="", role="", industry="", signal=""),
        )


@dataclass
class RouterContext(PromptContext):
    user_message: str = ""
    conversation_summary: str = ""


@dataclass
class TechSupportContext(PromptContext):
    pass


@dataclass
class ProjectManagerContext(PromptContext):
    pass

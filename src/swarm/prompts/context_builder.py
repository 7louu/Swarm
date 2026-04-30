import logging
from pathlib import Path
from typing import Optional

from swarm.database.models.user_agent_preference import UserAgentPreference
from swarm.knowledge.loader import KnowledgeLoader
from swarm.prompts.context import (
    MarketingContext,
    ProjectManagerContext,
    PromptContext,
    RouterContext,
    SalesContext,
    TechSupportContext,
)


class ContextBuilder:
    def __init__(
        self,
        knowledge_loader: KnowledgeLoader,
        templates_dir: str = "",
        config: Optional[dict] = None,
    ):
        self.knowledge_loader = knowledge_loader
        self.config = config or {}
        self._templates_dir = Path(templates_dir) / "system" if templates_dir else None
        self._template_cache: dict[str, str] = {}

    def get_system_prompt(self, agent_name: str, context: PromptContext) -> str:
        if self._templates_dir is None:
            raise RuntimeError("ContextBuilder was not initialised with a templates_dir")
        if agent_name not in self._template_cache:
            template_path = self._templates_dir / f"{agent_name}.txt"
            if not template_path.exists():
                raise FileNotFoundError(f"Template for agent '{agent_name}' not found at {template_path}")
            self._template_cache[agent_name] = template_path.read_text(encoding="utf-8")
        return self._template_cache[agent_name].format(**vars(context))

    @staticmethod
    def _format_custom_instructions(pref: Optional[UserAgentPreference]) -> str:
        if pref is None:
            return ""

        _TONE_MAP = {
            "formal": "Adopt a formal, structured tone throughout this conversation.",
            "casual": "Adopt a relaxed, conversational tone. Keep it friendly.",
            "concise": "Be very concise. Prefer short responses and bullet points over prose.",
            "detailed": "Be thorough and detailed in your responses. Explain your reasoning step by step.",
        }

        parts: list[str] = []
        if pref.tone_preset:
            tone_value = pref.tone_preset.value if hasattr(pref.tone_preset, "value") else str(pref.tone_preset)
            directive = _TONE_MAP.get(tone_value)
            if directive:
                parts.append(f"## Tone Preference\n{directive}")

        if pref.custom_instructions and pref.custom_instructions.strip():
            parts.append(f"## User Instructions\n{pref.custom_instructions.strip()}")

        if not parts:
            return ""

        return "\n\n".join(parts) + "\n\n"

    def build_router_context(
        self,
        user_message: str,
        messages: list,
        knowledge_override: Optional[str] = None,
    ) -> RouterContext:
        summary_parts = []
        for msg in messages[-3:]:
            role = getattr(msg, "type", "unknown")
            content = getattr(msg, "content", "")
            truncated = content[:50] if len(content) > 50 else content
            summary_parts.append(f"{role}: {truncated}")

        summary = " | ".join(summary_parts)

        logging.debug(f"RouterContext: summary length={len(summary)}, messages_in_summary={len(summary_parts)}")

        return RouterContext(
            user_message=user_message, conversation_summary=summary, knowledge_base=knowledge_override or ""
        )

    def build_tech_support_context(
        self,
        knowledge_override: Optional[str] = None,
        user_pref: Optional[UserAgentPreference] = None,
    ) -> TechSupportContext:
        try:
            knowledge = knowledge_override or self.knowledge_loader.load_domain("support")
        except FileNotFoundError:
            logging.warning("TechSupportContext: knowledge file not found for domain 'support'")
            knowledge = ""

        logging.debug(f"TechSupportContext: knowledge_size={len(knowledge)} chars")

        return TechSupportContext(
            agent_name="Clement SAMSON",
            knowledge_base=knowledge,
            custom_instructions=self._format_custom_instructions(user_pref),
        )

    def build_sales_context(
        self,
        knowledge_override: Optional[str] = None,
        user_pref: Optional[UserAgentPreference] = None,
    ) -> SalesContext:
        context = SalesContext.from_defaults()
        try:
            context.knowledge_base = knowledge_override or self.knowledge_loader.load_domain("sales")
        except FileNotFoundError:
            logging.warning("SalesContext: knowledge file not found for domain 'sales'")
            context.knowledge_base = ""

        logging.debug(f"SalesContext: knowledge_size={len(context.knowledge_base)} chars")
        context.custom_instructions = self._format_custom_instructions(user_pref)
        return context

    def build_project_manager_context(
        self,
        knowledge_override: Optional[str] = None,
        user_pref: Optional[UserAgentPreference] = None,
    ) -> ProjectManagerContext:
        try:
            knowledge = knowledge_override or self.knowledge_loader.load_domain("projects")
        except FileNotFoundError:
            logging.warning("ProjectManagerContext: knowledge file not found for domain 'projects'")
            knowledge = ""

        logging.debug(f"ProjectManagerContext: knowledge_size={len(knowledge)} chars")

        return ProjectManagerContext(
            agent_name="Eva MARCHAL",
            knowledge_base=knowledge,
            custom_instructions=self._format_custom_instructions(user_pref),
        )

    def build_marketing_context(
        self,
        knowledge_override: Optional[str] = None,
        user_pref: Optional[UserAgentPreference] = None,
    ) -> MarketingContext:
        context = MarketingContext.from_defaults()
        try:
            context.knowledge_base = knowledge_override or self.knowledge_loader.load_domain("marketing")
        except FileNotFoundError:
            logging.warning("MarketingContext: knowledge file not found for domain 'marketing'")
            context.knowledge_base = ""

        logging.debug("MarketingContext: knowledge_size=%d chars", len(context.knowledge_base))
        context.custom_instructions = self._format_custom_instructions(user_pref)
        return context

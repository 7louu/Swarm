import logging
from pathlib import Path
from typing import Optional

import yaml

from swarm.database.models.user_agent_preference import UserAgentPreference
from swarm.knowledge.loader import KnowledgeLoader
from swarm.prompts.context import (
    CommunicationStyle,
    MarketingContext,
    ProjectManagerContext,
    PromptContext,
    ProspectInformation,
    RouterContext,
    SalesContext,
    SupervisorContext,
    TechSupportContext,
)

_DEFAULTS_PATH = Path(__file__).parent / "agent_defaults.yaml"


def _load_defaults() -> dict:
    with _DEFAULTS_PATH.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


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
        _defaults = _load_defaults()
        self._agent_profiles: dict = _defaults["agents"]
        self._tone_directives: dict[str, str] = _defaults["tone_directives"]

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
    def _format_custom_instructions(pref: Optional[UserAgentPreference], tone_directives: dict[str, str]) -> str:
        if pref is None:
            return ""

        parts: list[str] = []
        if pref.tone_preset:
            tone_value = pref.tone_preset.value if hasattr(pref.tone_preset, "value") else str(pref.tone_preset)
            directive = tone_directives.get(tone_value)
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

    def build_supervisor_context(
        self,
        user_message: str,
        messages: list,
        agent_trail: Optional[list] = None,
        last_specialist_message: Optional[str] = None,
        hop_count: int = 0,
        knowledge_override: Optional[str] = None,
        pending_handoff: Optional[dict] = None,
    ) -> SupervisorContext:
        summary_parts = []
        for msg in messages[-3:]:
            role = getattr(msg, "type", "unknown")
            content = getattr(msg, "content", "")
            truncated = content[:50] if len(content) > 50 else content
            summary_parts.append(f"{role}: {truncated}")
        summary = " | ".join(summary_parts)

        if agent_trail:
            trail_summary = " -> ".join(entry.get("to_agent", "?") for entry in agent_trail)
        else:
            trail_summary = "(empty)"

        if last_specialist_message:
            excerpt = last_specialist_message[:300]
            if len(last_specialist_message) > 300:
                excerpt += "..."
        else:
            excerpt = "(none)"

        if pending_handoff:
            reason = pending_handoff.get("reason", "?")
            from_agent = pending_handoff.get("from_agent", "?")
            if reason == "handoff_request":
                target = pending_handoff.get("target_agent", "?")
                handoff_reason = pending_handoff.get("handoff_reason", "")
                detail = pending_handoff.get("summary", "")
                pending_summary = (
                    f"{from_agent} requested handoff -> {target} (reason: {handoff_reason}). Context: {detail[:200]}"
                )
            elif reason == "specialist_error":
                err = pending_handoff.get("error_class", "Error")
                pending_summary = f"{from_agent} raised {err}; consider routing to a different specialist or FINISH."
            elif reason == "timeout":
                pending_summary = f"{from_agent} timed out; consider routing to a different specialist or FINISH."
            else:
                pending_summary = f"{from_agent}: {reason}"
        else:
            pending_summary = "(none)"

        logging.debug(
            "SupervisorContext: summary_length=%d, trail_length=%d, hop_count=%d, pending_handoff=%s",
            len(summary),
            len(agent_trail) if agent_trail else 0,
            hop_count,
            "yes" if pending_handoff else "no",
        )

        return SupervisorContext(
            user_message=user_message,
            conversation_summary=summary,
            agent_trail_summary=trail_summary,
            last_specialist_excerpt=excerpt,
            hop_count=hop_count,
            pending_handoff_summary=pending_summary,
            knowledge_base=knowledge_override or "",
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
            agent_name=self._agent_profiles["tech_support"]["agent_name"],
            knowledge_base=knowledge,
            custom_instructions=self._format_custom_instructions(user_pref, self._tone_directives),
        )

    def build_sales_context(
        self,
        knowledge_override: Optional[str] = None,
        user_pref: Optional[UserAgentPreference] = None,
    ) -> SalesContext:
        config = self._agent_profiles["sales"]
        communication_style = config["communication_style"]
        prospect = config["prospect"]
        context = SalesContext(
            agent_name=config["agent_name"],
            persona=config["persona"],
            company_name=config["company_name"],
            communication_style=CommunicationStyle(
                tone=communication_style["tone"],
                rule=communication_style["rule"],
                message_length=communication_style["message_length"],
                validation=communication_style["validation"],
                mirroring=communication_style["mirroring"],
            ),
            platform=config["platform"],
            product_name=config["product_name"],
            target_audience=config["target_audience"],
            unique_selling_points=config["unique_selling_points"],
            sector=config["sector"],
            prospect=ProspectInformation(
                name=prospect["name"],
                company=prospect["company"],
                role=prospect["role"],
                industry=prospect["industry"],
                signal=prospect["signal"],
            ),
        )
        try:
            context.knowledge_base = knowledge_override or self.knowledge_loader.load_domain("sales")
        except FileNotFoundError:
            logging.warning("SalesContext: knowledge file not found for domain 'sales'")
            context.knowledge_base = ""

        logging.debug(f"SalesContext: knowledge_size={len(context.knowledge_base)} chars")
        context.custom_instructions = self._format_custom_instructions(user_pref, self._tone_directives)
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
            agent_name=self._agent_profiles["project_manager"]["agent_name"],
            knowledge_base=knowledge,
            custom_instructions=self._format_custom_instructions(user_pref, self._tone_directives),
        )

    def build_marketing_context(
        self,
        knowledge_override: Optional[str] = None,
        user_pref: Optional[UserAgentPreference] = None,
    ) -> MarketingContext:
        config = self._agent_profiles["marketing"]
        context = MarketingContext(
            agent_name=config["agent_name"],
            brand_voice=config["brand_voice"],
            content_pillars=config["content_pillars"],
            platform=config["platform"],
            target_audience=config["target_audience"],
            posting_guidelines=config["posting_guidelines"],
        )
        try:
            context.knowledge_base = knowledge_override or self.knowledge_loader.load_domain("marketing")
        except FileNotFoundError:
            logging.warning("MarketingContext: knowledge file not found for domain 'marketing'")
            context.knowledge_base = ""

        logging.debug("MarketingContext: knowledge_size=%d chars", len(context.knowledge_base))
        context.custom_instructions = self._format_custom_instructions(user_pref, self._tone_directives)
        return context

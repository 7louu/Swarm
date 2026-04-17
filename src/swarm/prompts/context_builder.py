import logging
from typing import Optional

from swarm.knowledge.loader import KnowledgeLoader
from swarm.prompts.context import (
    MarketingContext,
    ProjectManagerContext,
    RouterContext,
    SalesContext,
    TechSupportContext,
)


class ContextBuilder:
    def __init__(self, knowledge_loader: KnowledgeLoader, config: Optional[dict] = None):
        self.knowledge_loader = knowledge_loader
        self.config = config or {}

    def build_router_context(
        self, user_message: str, messages: list, knowledge_override: Optional[str] = None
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

    def build_tech_support_context(self, knowledge_override: Optional[str] = None) -> TechSupportContext:
        try:
            knowledge = knowledge_override or self.knowledge_loader.load_domain("support")
        except FileNotFoundError:
            logging.warning("TechSupportContext: knowledge file not found for domain 'support'")
            knowledge = ""

        logging.debug(f"TechSupportContext: knowledge_size={len(knowledge)} chars")

        return TechSupportContext(agent_name="Clement SAMSON", knowledge_base=knowledge)

    def build_sales_context(self, knowledge_override: Optional[str] = None) -> SalesContext:
        context = SalesContext.from_defaults()
        try:
            context.knowledge_base = knowledge_override or self.knowledge_loader.load_domain("sales")
        except FileNotFoundError:
            logging.warning("SalesContext: knowledge file not found for domain 'sales'")
            context.knowledge_base = ""

        logging.debug(f"SalesContext: knowledge_size={len(context.knowledge_base)} chars")

        return context

    def build_project_manager_context(self, knowledge_override: Optional[str] = None) -> ProjectManagerContext:
        try:
            knowledge = knowledge_override or self.knowledge_loader.load_domain("projects")
        except FileNotFoundError:
            logging.warning("ProjectManagerContext: knowledge file not found for domain 'projects'")
            knowledge = ""

        logging.debug(f"ProjectManagerContext: knowledge_size={len(knowledge)} chars")

        return ProjectManagerContext(agent_name="Nathalie ROCHE", knowledge_base=knowledge)

    def build_marketing_context(self, knowledge_override: Optional[str] = None) -> MarketingContext:
        context = MarketingContext.from_defaults()
        try:
            context.knowledge_base = knowledge_override or self.knowledge_loader.load_domain("marketing")
        except FileNotFoundError:
            logging.warning("MarketingContext: knowledge file not found for domain 'marketing'")
            context.knowledge_base = ""

        logging.debug("MarketingContext: knowledge_size=%d chars", len(context.knowledge_base))

        return context

"""Tool registry for creating tool instances with dependency injection."""

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from swarm.integrations.qdrant.client import QdrantService
from swarm.tools.crm_tools import CreateLeadTool, QualifyLeadTool, UpdateLeadTool
from swarm.tools.knowledge_search import KnowledgeSearchTool
from swarm.tools.project_tools import CreateProjectTool, CreateTaskTool, ListTasksTool, UpdateTaskTool
from swarm.tools.ticket_tools import CreateTicketTool, EscalateTicketTool, ListTicketsTool, UpdateTicketTool


class ToolRegistry:
    """Factory for creating tool instances with injected dependencies (session, services)."""

    def __init__(self, session: AsyncSession, qdrant_service: Optional[QdrantService] = None):
        """Initialize the tool registry with dependencies.

        Args:
            session: AsyncSession for database operations.
            qdrant_service: QdrantService for knowledge search. If None, knowledge_search tool will fail gracefully.
        """
        self.session = session
        self.qdrant_service = qdrant_service

    def get_tech_support_tools(self) -> list:
        """Get tools for tech support agent.

        Returns:
            List of tool instances: ticket tools + knowledge search.
        """
        return [
            CreateTicketTool(session=self.session),
            UpdateTicketTool(session=self.session),
            ListTicketsTool(session=self.session),
            EscalateTicketTool(session=self.session),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

    def get_sales_tools(self) -> list:
        """Get tools for sales agent.

        Returns:
            List of tool instances: CRM tools + knowledge search.
        """
        return [
            CreateLeadTool(session=self.session),
            UpdateLeadTool(session=self.session),
            QualifyLeadTool(session=self.session),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

    def get_pm_tools(self) -> list:
        """Get tools for project manager agent.

        Returns:
            List of tool instances: project tools + knowledge search.
        """
        return [
            CreateProjectTool(session=self.session),
            CreateTaskTool(session=self.session),
            UpdateTaskTool(session=self.session),
            ListTasksTool(session=self.session),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

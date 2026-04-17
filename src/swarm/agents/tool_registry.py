from typing import Optional

from sqlalchemy.ext.asyncio import async_sessionmaker

from swarm.integrations.qdrant.client import QdrantService
from swarm.tools.crm_tools import CreateLeadTool, QualifyLeadTool, UpdateLeadTool
from swarm.tools.knowledge_search import KnowledgeSearchTool
from swarm.tools.project_tools import CreateProjectTool, CreateTaskTool, ListTasksTool, UpdateTaskTool
from swarm.tools.ticket_tools import CreateTicketTool, EscalateTicketTool, ListTicketsTool, UpdateTicketTool


class ToolRegistry:
    def __init__(self, session_factory: async_sessionmaker, qdrant_service: Optional[QdrantService] = None):
        self.session_factory = session_factory
        self.qdrant_service = qdrant_service

    def get_tech_support_tools(self, session) -> list:
        return [
            CreateTicketTool(session=session),
            UpdateTicketTool(session=session),
            ListTicketsTool(session=session),
            EscalateTicketTool(session=session),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

    def get_sales_tools(self, session) -> list:
        return [
            CreateLeadTool(session=session),
            UpdateLeadTool(session=session),
            QualifyLeadTool(session=session),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

    def get_pm_tools(self, session) -> list:
        return [
            CreateProjectTool(session=session),
            CreateTaskTool(session=session),
            UpdateTaskTool(session=session),
            ListTasksTool(session=session),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

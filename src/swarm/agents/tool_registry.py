from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

from swarm.integrations.atlassian.client import AtlassianClient
from swarm.integrations.google_calendar.client import GoogleCalendarClient
from swarm.integrations.hubspot.client import HubspotClient
from swarm.integrations.linkedin.client import LinkedinClient
from swarm.integrations.qdrant.client import QdrantService
from swarm.tools.calendar_tools import CreateCalendarEventTool, ListCalendarEventsTool
from swarm.tools.crm_tools import CreateLeadTool, QualifyLeadTool, UpdateLeadTool
from swarm.tools.knowledge_search import KnowledgeSearchTool
from swarm.tools.marketing_tools import (
    ApproveDraftTool,
    CreateDraftTool,
    CreateScheduleTool,
    ListDraftsTool,
    ListSchedulesTool,
    PublishDraftTool,
    UpdateDraftTool,
)
from swarm.tools.project_tools import CreateProjectTool, CreateTaskTool, ListProjectsTool, ListTasksTool, UpdateTaskTool
from swarm.tools.ticket_tools import CreateTicketTool, EscalateTicketTool, ListTicketsTool, UpdateTicketTool


class ToolRegistry:
    def __init__(
        self,
        session_factory: async_sessionmaker,
        qdrant_service: Optional[QdrantService] = None,
        linkedin_client: Optional[LinkedinClient] = None,
        hubspot_client: Optional[HubspotClient] = None,
        atlassian_client: Optional[AtlassianClient] = None,
        google_calendar_client: Optional[GoogleCalendarClient] = None,
    ):
        self.session_factory = session_factory
        self.qdrant_service = qdrant_service
        self.linkedin_client = linkedin_client
        self.hubspot_client = hubspot_client
        self.atlassian_client = atlassian_client
        self.google_calendar_client = google_calendar_client

    def get_tech_support_tools(self, session, user_id: Optional[UUID] = None) -> list:
        return [
            CreateTicketTool(session=session, user_id=user_id, hubspot_client=self.hubspot_client),
            UpdateTicketTool(session=session, user_id=user_id, hubspot_client=self.hubspot_client),
            ListTicketsTool(session=session, user_id=user_id, hubspot_client=self.hubspot_client),
            EscalateTicketTool(session=session, user_id=user_id, hubspot_client=self.hubspot_client),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

    def get_sales_tools(self, session, user_id: Optional[UUID] = None) -> list:
        return [
            CreateLeadTool(session=session, user_id=user_id, hubspot_client=self.hubspot_client),
            UpdateLeadTool(session=session, user_id=user_id, hubspot_client=self.hubspot_client),
            QualifyLeadTool(session=session, user_id=user_id, hubspot_client=self.hubspot_client),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

    def get_pm_tools(self, session, user_id: Optional[UUID] = None) -> list:
        return [
            ListProjectsTool(session=session, user_id=user_id, atlassian_client=self.atlassian_client),
            CreateProjectTool(session=session, user_id=user_id, atlassian_client=self.atlassian_client),
            CreateTaskTool(session=session, user_id=user_id, atlassian_client=self.atlassian_client),
            UpdateTaskTool(session=session, user_id=user_id, atlassian_client=self.atlassian_client),
            ListTasksTool(session=session, user_id=user_id, atlassian_client=self.atlassian_client),
            CreateCalendarEventTool(
                session=session, user_id=user_id, google_calendar_client=self.google_calendar_client
            ),
            ListCalendarEventsTool(
                session=session, user_id=user_id, google_calendar_client=self.google_calendar_client
            ),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

    def get_marketing_tools(self, session, user_id: Optional[UUID] = None) -> list:
        return [
            CreateDraftTool(session=session, user_id=user_id),
            UpdateDraftTool(session=session, user_id=user_id),
            ListDraftsTool(session=session, user_id=user_id),
            ApproveDraftTool(session=session, user_id=user_id),
            PublishDraftTool(session=session, user_id=user_id, linkedin_client=self.linkedin_client),
            ListSchedulesTool(session=session, user_id=user_id),
            CreateScheduleTool(session=session, user_id=user_id),
            KnowledgeSearchTool(qdrant_service=self.qdrant_service),
        ]

    @staticmethod
    def _describe(tool_classes: list[type]) -> list[dict[str, str]]:
        described = []
        for cls in tool_classes:
            fields = getattr(cls, "model_fields", {})
            name = fields["name"].default if "name" in fields else cls.__name__
            description = fields["description"].default if "description" in fields else ""
            described.append({"name": name, "description": description})
        return described

    def describe_tech_support_tools(self) -> list[dict[str, str]]:
        return self._describe(
            [CreateTicketTool, UpdateTicketTool, ListTicketsTool, EscalateTicketTool, KnowledgeSearchTool]
        )

    def describe_sales_tools(self) -> list[dict[str, str]]:
        return self._describe([CreateLeadTool, UpdateLeadTool, QualifyLeadTool, KnowledgeSearchTool])

    def describe_pm_tools(self) -> list[dict[str, str]]:
        return self._describe(
            [ListProjectsTool, CreateProjectTool, CreateTaskTool, UpdateTaskTool, ListTasksTool, KnowledgeSearchTool]
        )

    def describe_marketing_tools(self) -> list[dict[str, str]]:
        return self._describe(
            [
                CreateDraftTool,
                ListDraftsTool,
                ApproveDraftTool,
                PublishDraftTool,
                ListSchedulesTool,
                CreateScheduleTool,
                KnowledgeSearchTool,
            ]
        )

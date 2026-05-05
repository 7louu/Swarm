"""Swarm tools package."""

from swarm.tools.base import SwarmBaseTool
from swarm.tools.crm_tools import CreateLeadTool, QualifyLeadTool, UpdateLeadTool
from swarm.tools.knowledge_search import KnowledgeSearchTool
from swarm.tools.project_tools import CreateProjectTool, CreateTaskTool, ListProjectsTool, ListTasksTool, UpdateTaskTool
from swarm.tools.response import ToolResponse
from swarm.tools.ticket_tools import CreateTicketTool, EscalateTicketTool, ListTicketsTool, UpdateTicketTool

__all__ = [
    # Base
    "SwarmBaseTool",
    "ToolResponse",
    # Knowledge
    "KnowledgeSearchTool",
    # Ticket tools
    "CreateTicketTool",
    "UpdateTicketTool",
    "ListTicketsTool",
    "EscalateTicketTool",
    # CRM tools
    "CreateLeadTool",
    "UpdateLeadTool",
    "QualifyLeadTool",
    # Project tools
    "CreateProjectTool",
    "ListProjectsTool",
    "CreateTaskTool",
    "UpdateTaskTool",
    "ListTasksTool",
]

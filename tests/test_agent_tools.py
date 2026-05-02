"""Unit tests for agent tools (Ticket, CRM, Project)."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.models.lead import Lead, LeadSource, LeadStatus
from swarm.database.models.project import Project, ProjectStatus
from swarm.database.models.task import Task, TaskPriority, TaskStatus
from swarm.database.models.ticket import Ticket, TicketPriority, TicketStatus
from swarm.tools.crm_tools import CreateLeadTool, QualifyLeadTool, UpdateLeadTool
from swarm.tools.project_tools import CreateProjectTool, CreateTaskTool, ListTasksTool, UpdateTaskTool
from swarm.tools.ticket_tools import CreateTicketTool, EscalateTicketTool, ListTicketsTool, UpdateTicketTool

TEST_USER_ID = uuid.uuid4()

# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def mock_session():
    """Mock AsyncSession for testing with proper SQLAlchemy result chaining."""
    session = AsyncMock(spec=AsyncSession)
    return session


def create_mock_result(first_result=None, all_results=None):
    """Helper to create properly chained SQLAlchemy result mock."""
    scalars = MagicMock()

    # For first(): if None is passed, make sure it returns None (not a MagicMock)
    if first_result is None:
        scalars.first = MagicMock(return_value=None)
    else:
        scalars.first = MagicMock(return_value=first_result)

    # For all(): return the list or empty list
    scalars.all = MagicMock(return_value=all_results if all_results is not None else [])

    result = MagicMock()
    result.scalars.return_value = scalars
    return result


@pytest.fixture
def ticket_id():
    return uuid.uuid4()


@pytest.fixture
def lead_id():
    return uuid.uuid4()


@pytest.fixture
def project_id():
    return uuid.uuid4()


@pytest.fixture
def task_id():
    return uuid.uuid4()


# ============================================================================
# TICKET TOOLS TESTS
# ============================================================================


class TestCreateTicketTool:
    """Tests for CreateTicketTool."""

    async def test_create_ticket_success(self, mock_session):
        """Test successful ticket creation with default status OPEN."""
        tool = CreateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        # Mock the add and commit behavior
        test_ticket = Ticket(
            id=uuid.uuid4(),
            title="Bug Report",
            description="Critical bug found",
            priority=TicketPriority.HIGH,
            status=TicketStatus.OPEN,
        )

        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        # Simulate refresh populating the object
        async def refresh_ticket(obj):
            obj.id = test_ticket.id

        mock_session.refresh.side_effect = refresh_ticket

        response = await tool._arun(title="Bug Report", description="Critical bug found", priority=TicketPriority.HIGH)

        assert response.success is True
        assert response.data["title"] == "Bug Report"
        assert response.data["status"] == "open"
        assert response.data["priority"] == "high"
        mock_session.add.assert_called_once()

    async def test_create_ticket_no_session(self):
        """Test ticket creation fails without session."""
        tool = CreateTicketTool(session=None)

        response = await tool._arun(title="Test", description="Test", priority=TicketPriority.MEDIUM)

        assert response.success is False
        assert "Database session not initialized" in response.error


class TestUpdateTicketTool:
    """Tests for UpdateTicketTool."""

    async def test_update_ticket_success(self, mock_session, ticket_id):
        """Test successful ticket update."""
        tool = UpdateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        test_ticket = Ticket(
            id=ticket_id,
            title="Bug Report",
            description="Original description",
            status=TicketStatus.OPEN,
            priority=TicketPriority.MEDIUM,
        )

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=test_ticket))
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(ticket_id=ticket_id, status=TicketStatus.IN_PROGRESS, notes="Working on fix")

        assert response.success is True
        assert response.data["status"] == "in_progress"
        mock_session.commit.assert_called_once()

    async def test_update_ticket_not_found(self, mock_session, ticket_id):
        """Test updating nonexistent ticket."""
        tool = UpdateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=None))

        response = await tool._arun(ticket_id=ticket_id, status=TicketStatus.RESOLVED)

        assert response.success is False
        assert "Ticket not found" in response.error


class TestListTicketsTool:
    """Tests for ListTicketsTool."""

    async def test_list_tickets_all(self, mock_session):
        """Test listing all tickets."""
        tool = ListTicketsTool(session=mock_session, user_id=TEST_USER_ID)

        tickets = [
            Ticket(id=uuid.uuid4(), title="T1", description="D1", status=TicketStatus.OPEN),
            Ticket(id=uuid.uuid4(), title="T2", description="D2", status=TicketStatus.IN_PROGRESS),
        ]

        mock_session.execute = AsyncMock(return_value=create_mock_result(all_results=tickets))

        response = await tool._arun()

        assert response.success is True
        assert response.data["total"] == 2
        assert len(response.data["tickets"]) == 2

    async def test_list_tickets_filter_by_status(self, mock_session):
        """Test listing tickets filtered by status."""
        tool = ListTicketsTool(session=mock_session, user_id=TEST_USER_ID)

        tickets = [
            Ticket(id=uuid.uuid4(), title="T1", description="D1", status=TicketStatus.OPEN),
        ]

        mock_session.execute = AsyncMock(return_value=create_mock_result(all_results=tickets))

        response = await tool._arun(status=TicketStatus.OPEN)

        assert response.success is True
        assert response.data["total"] == 1

    async def test_list_tickets_has_more_true(self, mock_session):
        """Test that fetching more than limit sets has_more=True."""
        tool = ListTicketsTool(session=mock_session, user_id=TEST_USER_ID)

        # limit=2, but repo returns limit+1=3 rows
        tickets = [Ticket(id=uuid.uuid4(), title=f"T{i}", description="D", status=TicketStatus.OPEN) for i in range(3)]
        mock_session.execute = AsyncMock(return_value=create_mock_result(all_results=tickets))

        response = await tool._arun(limit=2)

        assert response.success is True
        assert response.has_more is True
        assert response.data["total"] == 2
        assert len(response.data["tickets"]) == 2

    async def test_list_tickets_has_more_false(self, mock_session):
        """Test that fetching exactly limit rows sets has_more=False."""
        tool = ListTicketsTool(session=mock_session, user_id=TEST_USER_ID)

        tickets = [
            Ticket(id=uuid.uuid4(), title="T1", description="D", status=TicketStatus.OPEN),
        ]
        mock_session.execute = AsyncMock(return_value=create_mock_result(all_results=tickets))

        response = await tool._arun(limit=2)

        assert response.success is True
        assert response.has_more is False


class TestEscalateTicketTool:
    """Tests for EscalateTicketTool."""

    async def test_escalate_ticket_success(self, mock_session, ticket_id):
        """Test successful ticket escalation."""
        tool = EscalateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        test_ticket = Ticket(
            id=ticket_id,
            title="Bug Report",
            description="Description",
            status=TicketStatus.OPEN,
            priority=TicketPriority.MEDIUM,
        )

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=test_ticket))
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(ticket_id=ticket_id, reason="Customer very angry")

        assert response.success is True
        assert response.data["priority"] == "urgent"
        assert response.data["escalation_reason"] == "Customer very angry"
        mock_session.commit.assert_called_once()

    async def test_escalate_ticket_not_found(self, mock_session, ticket_id):
        """Test escalating nonexistent ticket."""
        tool = EscalateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=None))

        response = await tool._arun(ticket_id=ticket_id, reason="Test reason")

        assert response.success is False
        assert "Ticket not found" in response.error

    async def test_create_ticket_integrity_error(self, mock_session):
        """Test that IntegrityError returns an error response instead of raising."""
        tool = CreateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock(side_effect=IntegrityError("mock", {}, Exception("FK violation")))
        mock_session.rollback = AsyncMock()

        response = await tool._arun(title="Test", description="Desc", priority=TicketPriority.LOW)

        assert response.success is False
        assert "Constraint violation" in response.error
        mock_session.rollback.assert_called_once()


# ============================================================================
# CRM TOOLS TESTS
# ============================================================================


class TestCreateLeadTool:
    """Tests for CreateLeadTool."""

    async def test_create_lead_success(self, mock_session):
        """Test successful lead creation with default status NEW."""
        tool = CreateLeadTool(session=mock_session, user_id=TEST_USER_ID)

        test_lead = Lead(
            id=uuid.uuid4(),
            name="John Doe",
            email="john@example.com",
            company="ACME Corp",
            source=LeadSource.LNKD,
            status=LeadStatus.NEW,
        )

        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        async def refresh_lead(obj):
            obj.id = test_lead.id

        mock_session.refresh.side_effect = refresh_lead

        response = await tool._arun(
            name="John Doe", email="john@example.com", company="ACME Corp", source=LeadSource.LNKD
        )

        assert response.success is True
        assert response.data["name"] == "John Doe"
        assert response.data["status"] == "new"
        assert response.data["source"] == "linkedin"

    async def test_create_lead_no_session(self):
        """Test lead creation fails without session."""
        tool = CreateLeadTool(session=None)

        response = await tool._arun(name="Test", email="test@example.com", company="Test Corp", source=LeadSource.WEB)

        assert response.success is False
        assert "Database session not initialized" in response.error

    def test_create_lead_invalid_email_rejected(self):
        """Test that an invalid email raises a ValidationError on the input schema."""
        from swarm.tools.crm_tools import CreateLeadInput

        with pytest.raises(ValidationError):
            CreateLeadInput(name="Bad Lead", email="not-an-email")


class TestUpdateLeadTool:
    """Tests for UpdateLeadTool."""

    async def test_update_lead_success(self, mock_session, lead_id):
        """Test successful lead update."""
        tool = UpdateLeadTool(session=mock_session, user_id=TEST_USER_ID)

        test_lead = Lead(
            id=lead_id, name="John Doe", email="john@example.com", status=LeadStatus.NEW, notes="Initial notes"
        )

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=test_lead))
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(lead_id=lead_id, status=LeadStatus.CONTACTED, notes="Contacted via email")

        assert response.success is True
        assert response.data["status"] == "contacted"

    async def test_update_lead_not_found(self, mock_session, lead_id):
        """Test updating nonexistent lead."""
        tool = UpdateLeadTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=None))

        response = await tool._arun(lead_id=lead_id, status=LeadStatus.QUALIFIED)

        assert response.success is False
        assert "Lead not found" in response.error


class TestQualifyLeadTool:
    """Tests for QualifyLeadTool."""

    async def test_qualify_lead_success(self, mock_session, lead_id):
        """Test successful lead qualification."""
        tool = QualifyLeadTool(session=mock_session, user_id=TEST_USER_ID)

        test_lead = Lead(id=lead_id, name="John Doe", email="john@example.com", status=LeadStatus.CONTACTED)

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=test_lead))
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(lead_id=lead_id, notes="Budget approved, decision maker confirmed")

        assert response.success is True
        assert response.data["status"] == "qualified"
        assert response.data["qualification_notes"] == "Budget approved, decision maker confirmed"

    async def test_qualify_lead_not_found(self, mock_session, lead_id):
        """Test qualifying nonexistent lead."""
        tool = QualifyLeadTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=None))

        response = await tool._arun(lead_id=lead_id, notes="Test notes")

        assert response.success is False
        assert "Lead not found" in response.error


# ============================================================================
# PROJECT TOOLS TESTS
# ============================================================================


class TestCreateProjectTool:
    """Tests for CreateProjectTool."""

    async def test_create_project_success(self, mock_session):
        """Test successful project creation with default status ACTIVE."""
        tool = CreateProjectTool(session=mock_session, user_id=TEST_USER_ID)

        test_project = Project(
            id=uuid.uuid4(), name="Website Redesign", description="New marketing website", status=ProjectStatus.ACTIVE
        )

        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        async def refresh_project(obj):
            obj.id = test_project.id

        mock_session.refresh.side_effect = refresh_project

        response = await tool._arun(name="Website Redesign", description="New marketing website")

        assert response.success is True
        assert response.data["name"] == "Website Redesign"
        assert response.data["status"] == "active"

    async def test_create_project_no_session(self):
        """Test project creation fails without session."""
        tool = CreateProjectTool(session=None)

        response = await tool._arun(name="Test Project", description="Test")

        assert response.success is False
        assert "Database session not initialized" in response.error


class TestCreateTaskTool:
    """Tests for CreateTaskTool."""

    @pytest.mark.asyncio
    async def test_create_task_success_with_fk_validation(self, mock_session, project_id):
        """Test successful task creation with FK validation."""
        tool = CreateTaskTool(session=mock_session, user_id=TEST_USER_ID)

        test_project = Project(id=project_id, name="Website Redesign", status=ProjectStatus.ACTIVE)

        # Mock project query (FK validation) - should return the project
        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=test_project))
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        # Simulate task being refreshed after insert
        async def refresh_mock(obj):
            if isinstance(obj, Task):
                obj.id = uuid.uuid4()

        mock_session.refresh.side_effect = refresh_mock

        response = await tool._arun(
            project_id=project_id,
            title="Design homepage",
            description="Create mockups",
            priority=TaskPriority.HIGH,
        )

        assert response.success is True
        assert response.data["title"] == "Design homepage"
        assert response.data["status"] == "todo"
        # Verify FK validation was performed (execute called for project query)
        assert mock_session.execute.called

    async def test_create_task_project_not_found(self, mock_session, project_id):
        """Test task creation fails when project doesn't exist (FK validation)."""
        tool = CreateTaskTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=None))

        response = await tool._arun(
            project_id=project_id, title="Design homepage", description="Create mockups", priority=TaskPriority.HIGH
        )

        assert response.success is False
        assert "Project not found" in response.error


class TestUpdateTaskTool:
    """Tests for UpdateTaskTool."""

    async def test_update_task_success(self, mock_session, task_id):
        """Test successful task update."""
        tool = UpdateTaskTool(session=mock_session, user_id=TEST_USER_ID)

        test_task = Task(
            id=task_id,
            project_id=uuid.uuid4(),
            title="Design homepage",
            description="Create mockups",
            status=TaskStatus.TODO,
        )

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=test_task))
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(task_id=task_id, status=TaskStatus.IN_PROGRESS, notes="Started design work")

        assert response.success is True
        assert response.data["status"] == "in_progress"

    async def test_update_task_not_found(self, mock_session, task_id):
        """Test updating nonexistent task."""
        tool = UpdateTaskTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.execute = AsyncMock(return_value=create_mock_result(first_result=None))

        response = await tool._arun(task_id=task_id, status=TaskStatus.DONE)

        assert response.success is False
        assert "Task not found" in response.error


class TestListTasksTool:
    """Tests for ListTasksTool."""

    async def test_list_tasks_all(self, mock_session):
        """Test listing all tasks."""
        tool = ListTasksTool(session=mock_session, user_id=TEST_USER_ID)

        project_id = uuid.uuid4()
        tasks = [
            Task(
                id=uuid.uuid4(),
                project_id=project_id,
                title="Task 1",
                description="D1",
                status=TaskStatus.TODO,
            ),
            Task(
                id=uuid.uuid4(),
                project_id=project_id,
                title="Task 2",
                description="D2",
                status=TaskStatus.IN_PROGRESS,
            ),
        ]

        mock_session.execute = AsyncMock(return_value=create_mock_result(all_results=tasks))

        response = await tool._arun()

        assert response.success is True
        assert response.data["total"] == 2
        assert len(response.data["tasks"]) == 2

    async def test_list_tasks_filter_by_project(self, mock_session):
        """Test listing tasks filtered by project."""
        tool = ListTasksTool(session=mock_session, user_id=TEST_USER_ID)

        project_id = uuid.uuid4()
        tasks = [
            Task(
                id=uuid.uuid4(),
                project_id=project_id,
                title="Task 1",
                description="D1",
                status=TaskStatus.TODO,
            ),
        ]

        mock_session.execute = AsyncMock(return_value=create_mock_result(all_results=tasks))

        response = await tool._arun(project_id=project_id)

        assert response.success is True
        assert response.data["total"] == 1
        assert response.data["tasks"][0]["project_id"] == str(project_id)

    async def test_list_tasks_filter_by_status(self, mock_session):
        """Test listing tasks filtered by status."""
        tool = ListTasksTool(session=mock_session, user_id=TEST_USER_ID)

        tasks = [
            Task(
                id=uuid.uuid4(),
                project_id=uuid.uuid4(),
                title="Task 1",
                description="D1",
                status=TaskStatus.DONE,
            ),
        ]

        mock_session.execute = AsyncMock(return_value=create_mock_result(all_results=tasks))

        response = await tool._arun(status=TaskStatus.DONE)

        assert response.success is True
        assert response.data["total"] == 1

    async def test_list_tasks_has_more_true(self, mock_session):
        """Test that fetching more than limit sets has_more=True."""
        tool = ListTasksTool(session=mock_session, user_id=TEST_USER_ID)

        project_id = uuid.uuid4()
        tasks = [
            Task(id=uuid.uuid4(), project_id=project_id, title=f"T{i}", description="D", status=TaskStatus.TODO)
            for i in range(3)
        ]
        mock_session.execute = AsyncMock(return_value=create_mock_result(all_results=tasks))

        response = await tool._arun(limit=2)

        assert response.success is True
        assert response.has_more is True
        assert response.data["total"] == 2

    async def test_list_tasks_has_more_false(self, mock_session):
        """Test that fetching at or below limit sets has_more=False."""
        tool = ListTasksTool(session=mock_session, user_id=TEST_USER_ID)

        tasks = [
            Task(id=uuid.uuid4(), project_id=uuid.uuid4(), title="T1", description="D", status=TaskStatus.TODO),
        ]
        mock_session.execute = AsyncMock(return_value=create_mock_result(all_results=tasks))

        response = await tool._arun(limit=2)

        assert response.success is True
        assert response.has_more is False


# ============================================================================
# TOOL REGISTRY TESTS
# ============================================================================


class TestToolRegistry:
    """Tests for ToolRegistry dependency injection."""

    def test_tool_registry_creates_tech_support_tools(self, mock_session):
        """Test ToolRegistry creates tech support tool set."""
        from swarm.agents.tool_registry import ToolRegistry

        registry = ToolRegistry(session_factory=MagicMock(), qdrant_service=None)
        tools = registry.get_tech_support_tools(session=mock_session, user_id=TEST_USER_ID)

        assert len(tools) == 5
        tool_names = {t.name for t in tools}
        expected = {"create_ticket", "update_ticket", "list_tickets", "escalate_ticket", "knowledge_search"}
        assert tool_names == expected

    def test_tool_registry_creates_sales_tools(self, mock_session):
        """Test ToolRegistry creates sales tool set."""
        from swarm.agents.tool_registry import ToolRegistry

        registry = ToolRegistry(session_factory=MagicMock(), qdrant_service=None)
        tools = registry.get_sales_tools(session=mock_session, user_id=TEST_USER_ID)

        assert len(tools) == 4
        tool_names = {t.name for t in tools}
        expected = {"create_lead", "update_lead", "qualify_lead", "knowledge_search"}
        assert tool_names == expected

    def test_tool_registry_creates_pm_tools(self, mock_session):
        """Test ToolRegistry creates PM tool set."""
        from swarm.agents.tool_registry import ToolRegistry

        registry = ToolRegistry(session_factory=MagicMock(), qdrant_service=None)
        tools = registry.get_pm_tools(session=mock_session, user_id=TEST_USER_ID)

        assert len(tools) == 5
        tool_names = {t.name for t in tools}
        expected = {"create_project", "create_task", "update_task", "list_tasks", "knowledge_search"}
        assert tool_names == expected

    def test_tool_registry_injects_session(self, mock_session):
        """Test that tool registry injects session into tools."""
        from swarm.agents.tool_registry import ToolRegistry

        registry = ToolRegistry(session_factory=MagicMock(), qdrant_service=None)
        tools = registry.get_tech_support_tools(session=mock_session, user_id=TEST_USER_ID)

        # Check that session is injected (first tool is ticket tool)
        assert tools[0].session == mock_session

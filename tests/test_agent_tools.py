"""Unit tests for agent tools (Ticket, CRM, Project)."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.models.project import Project, ProjectStatus
from swarm.database.models.task import Task, TaskPriority, TaskStatus
from swarm.database.repositories.lead_repository import LeadDTO, LeadSource, LeadStatus
from swarm.database.repositories.ticket_repository import (
    HubspotNotConnectedError,
    TicketDTO,
    TicketPriority,
    TicketStatus,
)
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


def _dto(
    *,
    id: str = "100",
    title: str = "Bug",
    description: str = "desc",
    status: TicketStatus = TicketStatus.OPEN,
    priority: TicketPriority = TicketPriority.MEDIUM,
    assigned_to: str | None = None,
) -> TicketDTO:
    return TicketDTO(
        id=id,
        title=title,
        description=description,
        status=status,
        priority=priority,
        assigned_to=assigned_to,
    )


class FakeTicketRepository:
    """Minimal in-memory fake of HubspotTicketRepository for tool unit tests."""

    def __init__(
        self,
        *,
        get_result: TicketDTO | None = None,
        list_result: tuple[list[TicketDTO], str | None] = ([], None),
        create_result: TicketDTO | None = None,
        update_result: TicketDTO | None = None,
        escalate_result: TicketDTO | None = None,
        create_raises: Exception | None = None,
    ):
        self._get_result = get_result
        self._list_result = list_result
        self._create_result = create_result or _dto()
        self._update_result = update_result
        self._escalate_result = escalate_result
        self._create_raises = create_raises
        self.create_calls: list[dict] = []
        self.update_calls: list[dict] = []
        self.list_calls: list[dict] = []
        self.escalate_calls: list[dict] = []

    async def create(self, *, title, description, priority):
        if self._create_raises is not None:
            raise self._create_raises
        self.create_calls.append({"title": title, "description": description, "priority": priority})
        return _dto(title=title, description=description, priority=priority)

    async def get(self, ticket_id):
        return self._get_result

    async def list(self, *, status=None, assigned_to=None, text_query=None, limit=20, after=None):
        self.list_calls.append({"status": status, "assigned_to": assigned_to, "limit": limit})
        return self._list_result

    async def update(self, ticket_id, *, status=None, priority=None, notes_to_append=None):
        self.update_calls.append({"ticket_id": ticket_id, "status": status, "notes": notes_to_append})
        return self._update_result

    async def escalate(self, ticket_id, *, reason):
        self.escalate_calls.append({"ticket_id": ticket_id, "reason": reason})
        return self._escalate_result


@pytest.fixture
def patch_repo(monkeypatch):
    """Patch `make_ticket_repository` in ticket_tools to return a fake repo."""

    def _install(repo):
        async def _factory(user_id, session, hubspot_client):
            if isinstance(repo, Exception):
                raise repo
            return repo

        monkeypatch.setattr("swarm.tools.ticket_tools.make_ticket_repository", _factory)

    return _install


class TestCreateTicketTool:
    """Tests for CreateTicketTool."""

    async def test_create_ticket_success(self, mock_session, patch_repo):
        repo = FakeTicketRepository()
        patch_repo(repo)
        tool = CreateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(
            title="Bug Report",
            description="Critical bug found",
            priority=TicketPriority.HIGH,
        )

        assert response.success is True
        assert response.data["title"] == "Bug Report"
        assert response.data["status"] == "open"
        assert response.data["priority"] == "high"
        assert repo.create_calls[0]["title"] == "Bug Report"

    async def test_create_ticket_no_session(self):
        tool = CreateTicketTool(session=None)

        response = await tool._arun(title="Test", description="Test", priority=TicketPriority.MEDIUM)

        assert response.success is False
        assert "Database session not initialized" in response.error

    async def test_create_ticket_hubspot_not_connected(self, mock_session, patch_repo):
        patch_repo(HubspotNotConnectedError())
        tool = CreateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(title="Test", description="Desc", priority=TicketPriority.LOW)

        assert response.success is False
        assert "HubSpot is not connected" in response.error


class TestUpdateTicketTool:
    """Tests for UpdateTicketTool."""

    async def test_update_ticket_success(self, mock_session, patch_repo):
        repo = FakeTicketRepository(update_result=_dto(id="42", status=TicketStatus.IN_PROGRESS))
        patch_repo(repo)
        tool = UpdateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(ticket_id="42", status=TicketStatus.IN_PROGRESS, notes="Working on fix")

        assert response.success is True
        assert response.data["status"] == "in_progress"
        assert repo.update_calls[0]["ticket_id"] == "42"

    async def test_update_ticket_not_found(self, mock_session, patch_repo):
        repo = FakeTicketRepository(update_result=None)
        patch_repo(repo)
        tool = UpdateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(ticket_id="99", status=TicketStatus.RESOLVED)

        assert response.success is False
        assert "Ticket not found" in response.error


class TestListTicketsTool:
    """Tests for ListTicketsTool."""

    async def test_list_tickets_all(self, mock_session, patch_repo):
        repo = FakeTicketRepository(
            list_result=(
                [_dto(id="1", title="T1"), _dto(id="2", title="T2", status=TicketStatus.IN_PROGRESS)],
                None,
            )
        )
        patch_repo(repo)
        tool = ListTicketsTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun()

        assert response.success is True
        assert response.data["total"] == 2
        assert len(response.data["tickets"]) == 2

    async def test_list_tickets_filter_by_status(self, mock_session, patch_repo):
        repo = FakeTicketRepository(list_result=([_dto(id="1")], None))
        patch_repo(repo)
        tool = ListTicketsTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(status=TicketStatus.OPEN)

        assert response.success is True
        assert response.data["total"] == 1
        assert repo.list_calls[0]["status"] == TicketStatus.OPEN

    async def test_list_tickets_has_more_true(self, mock_session, patch_repo):
        repo = FakeTicketRepository(
            list_result=(
                [_dto(id=str(i)) for i in range(2)],
                "cursor-xyz",
            )
        )
        patch_repo(repo)
        tool = ListTicketsTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(limit=2)

        assert response.success is True
        assert response.has_more is True
        assert response.data["next_cursor"] == "cursor-xyz"

    async def test_list_tickets_has_more_false(self, mock_session, patch_repo):
        repo = FakeTicketRepository(list_result=([_dto(id="1")], None))
        patch_repo(repo)
        tool = ListTicketsTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(limit=2)

        assert response.success is True
        assert response.has_more is False


class TestEscalateTicketTool:
    """Tests for EscalateTicketTool."""

    async def test_escalate_ticket_success(self, mock_session, patch_repo):
        repo = FakeTicketRepository(escalate_result=_dto(id="42", priority=TicketPriority.URGENT))
        patch_repo(repo)
        tool = EscalateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(ticket_id="42", reason="Customer very angry")

        assert response.success is True
        assert response.data["priority"] == "urgent"
        assert response.data["escalation_reason"] == "Customer very angry"

    async def test_escalate_ticket_not_found(self, mock_session, patch_repo):
        repo = FakeTicketRepository(escalate_result=None)
        patch_repo(repo)
        tool = EscalateTicketTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(ticket_id="99", reason="Test reason")

        assert response.success is False
        assert "Ticket not found" in response.error


# ============================================================================
# CRM TOOLS TESTS
# ============================================================================


def _lead_dto(
    *,
    id: str = "200",
    name: str = "John Doe",
    email: str | None = "john@example.com",
    company: str | None = "ACME Corp",
    status: LeadStatus = LeadStatus.NEW,
    source: LeadSource = LeadSource.OTH,
    notes: str | None = None,
) -> LeadDTO:
    return LeadDTO(
        id=id,
        name=name,
        email=email,
        company=company,
        status=status,
        source=source,
        notes=notes,
    )


class FakeLeadRepository:
    """Minimal in-memory fake of HubspotLeadRepository for tool unit tests."""

    def __init__(
        self,
        *,
        create_result: LeadDTO | None = None,
        update_result: LeadDTO | None = None,
        qualify_result: LeadDTO | None = None,
    ):
        self._create_result = create_result
        self._update_result = update_result
        self._qualify_result = qualify_result
        self.create_calls: list[dict] = []
        self.update_calls: list[dict] = []
        self.qualify_calls: list[dict] = []

    async def create(self, *, name, email, company, source, notes=None, linkedin_url=None, phone=None):
        self.create_calls.append({"name": name, "email": email, "company": company, "source": source, "notes": notes})
        return self._create_result or _lead_dto(name=name, email=email, company=company, source=source)

    async def update(self, lead_id, *, status=None, notes_to_append=None):
        self.update_calls.append({"lead_id": lead_id, "status": status, "notes": notes_to_append})
        return self._update_result

    async def qualify(self, lead_id, *, reason):
        self.qualify_calls.append({"lead_id": lead_id, "reason": reason})
        return self._qualify_result


@pytest.fixture
def patch_lead_repo(monkeypatch):
    """Patch `make_lead_repository` in crm_tools to return a fake repo (or raise)."""

    def _install(repo):
        async def _factory(user_id, session, hubspot_client):
            if isinstance(repo, Exception):
                raise repo
            return repo

        monkeypatch.setattr("swarm.tools.crm_tools.make_lead_repository", _factory)

    return _install


class TestCreateLeadTool:
    """Tests for CreateLeadTool."""

    async def test_create_lead_success(self, mock_session, patch_lead_repo):
        repo = FakeLeadRepository()
        patch_lead_repo(repo)
        tool = CreateLeadTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(
            name="John Doe", email="john@example.com", company="ACME Corp", source=LeadSource.LNKD
        )

        assert response.success is True
        assert response.data["name"] == "John Doe"
        assert response.data["status"] == "new"
        assert response.data["source"] == "linkedin"
        assert repo.create_calls[0]["name"] == "John Doe"

    async def test_create_lead_no_session(self):
        tool = CreateLeadTool(session=None)

        response = await tool._arun(name="Test", email="test@example.com", company="Test Corp", source=LeadSource.WEB)

        assert response.success is False
        assert "Database session not initialized" in response.error

    async def test_create_lead_hubspot_not_connected(self, mock_session, patch_lead_repo):
        patch_lead_repo(HubspotNotConnectedError())
        tool = CreateLeadTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(name="Test", source=LeadSource.OTH)

        assert response.success is False
        assert "HubSpot is not connected" in response.error

    def test_create_lead_invalid_email_rejected(self):
        from swarm.tools.crm_tools import CreateLeadInput

        with pytest.raises(ValidationError):
            CreateLeadInput(name="Bad Lead", email="not-an-email")


class TestUpdateLeadTool:
    """Tests for UpdateLeadTool."""

    async def test_update_lead_success(self, mock_session, patch_lead_repo):
        repo = FakeLeadRepository(update_result=_lead_dto(id="42", status=LeadStatus.CONTACTED))
        patch_lead_repo(repo)
        tool = UpdateLeadTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(lead_id="42", status=LeadStatus.CONTACTED, notes="Contacted via email")

        assert response.success is True
        assert response.data["status"] == "contacted"
        assert repo.update_calls[0]["lead_id"] == "42"
        assert repo.update_calls[0]["notes"] == "Contacted via email"

    async def test_update_lead_not_found(self, mock_session, patch_lead_repo):
        repo = FakeLeadRepository(update_result=None)
        patch_lead_repo(repo)
        tool = UpdateLeadTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(lead_id="99", status=LeadStatus.QUALIFIED)

        assert response.success is False
        assert "Lead not found" in response.error


class TestQualifyLeadTool:
    """Tests for QualifyLeadTool."""

    async def test_qualify_lead_success(self, mock_session, patch_lead_repo):
        repo = FakeLeadRepository(qualify_result=_lead_dto(id="42", status=LeadStatus.QUALIFIED))
        patch_lead_repo(repo)
        tool = QualifyLeadTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(lead_id="42", notes="Budget approved, decision maker confirmed")

        assert response.success is True
        assert response.data["status"] == "qualified"
        assert response.data["qualification_notes"] == "Budget approved, decision maker confirmed"
        assert repo.qualify_calls[0]["reason"] == "Budget approved, decision maker confirmed"

    async def test_qualify_lead_not_found(self, mock_session, patch_lead_repo):
        repo = FakeLeadRepository(qualify_result=None)
        patch_lead_repo(repo)
        tool = QualifyLeadTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(lead_id="99", notes="Test notes")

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

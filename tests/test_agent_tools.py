"""Unit tests for agent tools (Ticket, CRM, Project)."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.repositories.lead_repository import LeadDTO, LeadSource, LeadStatus
from swarm.database.repositories.project_repository import (
    JiraLead,
    ProjectDTO,
)
from swarm.database.repositories.task_repository import (
    JiraNotConnectedError,
    TaskDTO,
    TaskPriority,
)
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
# PROJECT TOOLS TESTS (Jira-backed)
# ============================================================================


def _project_dto(*, project_id: str = "p1", key: str = "PROJ", name: str = "P") -> ProjectDTO:
    return ProjectDTO(
        id=project_id,
        key=key,
        name=name,
        description=None,
        cloud_id="cloud-1",
        lead=JiraLead(account_id="acct-1", display_name="Lead"),
    )


def _task_dto(
    *,
    task_id: str = "t1",
    key: str = "PROJ-1",
    project_key: str = "PROJ",
    title: str = "T",
    priority: TaskPriority = TaskPriority.MEDIUM,
    status_name: str = "To Do",
) -> TaskDTO:
    return TaskDTO(
        id=task_id,
        key=key,
        project_key=project_key,
        title=title,
        description=None,
        status_name=status_name,
        status_category="new",
        priority=priority,
        cloud_id="cloud-1",
    )


class FakeProjectRepository:
    def __init__(self, *, create_result=None):
        self._create = create_result or _project_dto()

    async def create(self, cloud_id, **_kwargs):
        return self._create


class FakeTaskRepository:
    def __init__(
        self,
        *,
        get_result=None,
        list_result=([], None),
        create_result=None,
        update_result=None,
        transition_result=None,
        transition_error: Exception | None = None,
    ):
        self._get = get_result
        self._list = list_result
        self._create = create_result or _task_dto()
        self._update = update_result
        self._transition = transition_result
        self._transition_error = transition_error

    async def get(self, cloud_id, issue_id_or_key):
        return self._get

    async def list_for_project(self, cloud_id, project_key, **_kwargs):
        return self._list

    async def create(self, cloud_id, **_kwargs):
        return self._create

    async def update(self, cloud_id, issue_id_or_key, **_kwargs):
        return self._update

    async def transition(self, cloud_id, issue_id_or_key, *, target_status_name):
        if self._transition_error is not None:
            raise self._transition_error
        return self._transition


_FAKE_SITES = [{"cloud_id": "cloud-1", "name": "Acme"}]


def _fake_atlassian_client():
    from swarm.integrations.atlassian.client import AtlassianClient

    return MagicMock(spec=AtlassianClient)


@pytest.fixture
def patch_project_repo(monkeypatch):
    def _apply(repo_or_exc, sites=_FAKE_SITES):
        async def _factory(user_id, session, atlassian_client):
            if isinstance(repo_or_exc, Exception):
                raise repo_or_exc
            return repo_or_exc, sites

        monkeypatch.setattr("swarm.tools.project_tools.make_project_repository", _factory)

    return _apply


@pytest.fixture
def patch_task_tools_repo(monkeypatch):
    def _apply(repo_or_exc, sites=_FAKE_SITES):
        async def _factory(user_id, session, atlassian_client):
            if isinstance(repo_or_exc, Exception):
                raise repo_or_exc
            return repo_or_exc, sites

        monkeypatch.setattr("swarm.tools.project_tools.make_task_repository", _factory)

    return _apply


class TestCreateProjectTool:
    @pytest.mark.asyncio
    async def test_create_project_success(self, mock_session, patch_project_repo):
        patch_project_repo(FakeProjectRepository(create_result=_project_dto(key="NEW", name="New")))
        tool = CreateProjectTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(key="NEW", name="New", lead_account_id="acct-1")
        assert response.success is True
        assert response.data["key"] == "NEW"
        assert response.data["name"] == "New"

    @pytest.mark.asyncio
    async def test_create_project_atlassian_not_connected(self, mock_session, patch_project_repo):
        patch_project_repo(JiraNotConnectedError())
        tool = CreateProjectTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(key="NEW", name="New", lead_account_id="acct-1")
        assert response.success is False
        assert "Atlassian is not connected" in response.error

    @pytest.mark.asyncio
    async def test_create_project_no_session(self):
        tool = CreateProjectTool(session=None, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(key="NEW", name="New", lead_account_id="acct-1")
        assert response.success is False
        assert "Database session not initialized" in response.error


class TestCreateTaskTool:
    @pytest.mark.asyncio
    async def test_create_task_success(self, mock_session, patch_task_tools_repo):
        patch_task_tools_repo(FakeTaskRepository(create_result=_task_dto(key="PROJ-5", title="Design")))
        tool = CreateTaskTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(
            project_key="PROJ",
            title="Design",
            description="Mockups",
            priority=TaskPriority.HIGH,
        )
        assert response.success is True
        assert response.data["task_key"] == "PROJ-5"
        assert response.data["title"] == "Design"

    @pytest.mark.asyncio
    async def test_create_task_atlassian_not_connected(self, mock_session, patch_task_tools_repo):
        patch_task_tools_repo(JiraNotConnectedError())
        tool = CreateTaskTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(
            project_key="PROJ",
            title="Design",
            description="Mockups",
            priority=TaskPriority.HIGH,
        )
        assert response.success is False
        assert "Atlassian is not connected" in response.error


class TestUpdateTaskTool:
    @pytest.mark.asyncio
    async def test_update_task_priority_success(self, mock_session, patch_task_tools_repo):
        updated = _task_dto(key="PROJ-1", priority=TaskPriority.HIGH)
        patch_task_tools_repo(FakeTaskRepository(update_result=updated))
        tool = UpdateTaskTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(task_key="PROJ-1", priority=TaskPriority.HIGH)
        assert response.success is True
        assert response.data["priority"] == "high"

    @pytest.mark.asyncio
    async def test_update_task_invalid_transition(self, mock_session, patch_task_tools_repo):
        from swarm.integrations.atlassian.client import JiraTransitionError

        repo = FakeTaskRepository(
            transition_error=JiraTransitionError(
                "Status 'Closed' is not a valid transition for this issue.",
                available=["In Progress", "Done"],
            )
        )
        patch_task_tools_repo(repo)
        tool = UpdateTaskTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(task_key="PROJ-1", status_name="Closed")
        assert response.success is False
        assert "Invalid transition" in response.error
        assert "In Progress" in response.error

    @pytest.mark.asyncio
    async def test_update_task_not_found(self, mock_session, patch_task_tools_repo):
        # No status_name and no field updates -> repo.get is called and returns None.
        patch_task_tools_repo(FakeTaskRepository(get_result=None))
        tool = UpdateTaskTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(task_key="PROJ-99")
        assert response.success is False
        assert "Task not found" in response.error


class TestListTasksTool:
    @pytest.mark.asyncio
    async def test_list_tasks_success(self, mock_session, patch_task_tools_repo):
        tasks = [_task_dto(task_id=str(i), key=f"PROJ-{i}") for i in range(2)]
        patch_task_tools_repo(FakeTaskRepository(list_result=(tasks, None)))
        tool = ListTasksTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(project_key="PROJ", limit=20)
        assert response.success is True
        assert len(response.data["tasks"]) == 2

    @pytest.mark.asyncio
    async def test_list_tasks_filter_by_status(self, mock_session, patch_task_tools_repo):
        tasks = [_task_dto(task_id="1", key="PROJ-1", status_name="Done")]
        patch_task_tools_repo(FakeTaskRepository(list_result=(tasks, None)))
        tool = ListTasksTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(project_key="PROJ", status="Done", limit=20)
        assert response.success is True
        assert len(response.data["tasks"]) == 1

    @pytest.mark.asyncio
    async def test_list_tasks_atlassian_not_connected(self, mock_session, patch_task_tools_repo):
        patch_task_tools_repo(JiraNotConnectedError())
        tool = ListTasksTool(session=mock_session, user_id=TEST_USER_ID, atlassian_client=_fake_atlassian_client())
        response = await tool._arun(project_key="PROJ", limit=20)
        assert response.success is False
        assert "Atlassian is not connected" in response.error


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

        assert len(tools) == 6
        tool_names = {t.name for t in tools}
        expected = {"list_projects", "create_project", "create_task", "update_task", "list_tasks", "knowledge_search"}
        assert tool_names == expected

    def test_tool_registry_injects_session(self, mock_session):
        """Test that tool registry injects session into tools."""
        from swarm.agents.tool_registry import ToolRegistry

        registry = ToolRegistry(session_factory=MagicMock(), qdrant_service=None)
        tools = registry.get_tech_support_tools(session=mock_session, user_id=TEST_USER_ID)

        # Check that session is injected (first tool is ticket tool)
        assert tools[0].session == mock_session

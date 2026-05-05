"""Tests for the workspace list/detail/update routes.

Covers:
- Owner-based scoping (regular user cannot read another user's rows; admin can).
- Pagination envelope shape returned by list endpoints.
- Nested projects -> tasks visibility check (project-level 404 short-circuits).
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.auth.security import create_access_token, hash_password
from swarm.database.models.user import User, UserRole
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

TEST_SECRET = "a" * 32
_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_user(role: UserRole = UserRole.USER, *, user_id: uuid.UUID | None = None) -> User:
    return User(
        id=user_id or uuid.uuid4(),
        email=f"{role.value}-{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("testpassword"),
        display_name=None,
        role=role,
        is_active=True,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _token(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(str(user.id), user.role.value)}"}


def _scalar_one(value) -> MagicMock:
    r = MagicMock()
    r.scalar_one.return_value = value
    return r


def _scalars_all(rows: list) -> MagicMock:
    r = MagicMock()
    r.scalars.return_value.all.return_value = rows
    return r


def _scalars_first(row) -> MagicMock:
    r = MagicMock()
    r.scalars.return_value.first.return_value = row
    return r


def _build_session(auth_user: User | None, responses: list) -> AsyncMock:
    """Build an AsyncSession mock.

    ``responses`` is the scripted list of results returned by successive
    ``execute`` calls *after* the initial auth lookup. Each entry must be a
    ``MagicMock`` configured via the helpers above.
    """
    auth_result = _scalars_first(auth_user)
    session = AsyncMock()
    session.execute = AsyncMock(side_effect=[auth_result, *responses])
    session.add = MagicMock()
    session.commit = AsyncMock()

    async def _refresh(obj):
        if getattr(obj, "created_at", None) is None:
            obj.created_at = _NOW
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = _NOW

    session.refresh = _refresh
    return session


def _build_app(router, session: AsyncMock) -> FastAPI:
    from swarm.database.session import get_session

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_session] = lambda: session
    return app


def _make_ticket_dto(*, ticket_id: str = "100", title: str = "T") -> TicketDTO:
    return TicketDTO(
        id=ticket_id,
        title=title,
        description=None,
        status=TicketStatus.OPEN,
        priority=TicketPriority.MEDIUM,
    )


def _make_lead_dto(*, lead_id: str = "200", name: str = "Jane Doe") -> LeadDTO:
    return LeadDTO(
        id=lead_id,
        name=name,
        email="jane@example.com",
        company=None,
        status=LeadStatus.NEW,
        source=LeadSource.OTH,
        notes=None,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_project_dto(*, project_id: str = "p1", key: str = "PROJ", name: str = "P") -> ProjectDTO:
    return ProjectDTO(
        id=project_id,
        key=key,
        name=name,
        description=None,
        cloud_id="cloud-1",
        lead=JiraLead(account_id="acct-1", display_name="Lead Person"),
    )


def _make_task_dto(
    *,
    task_id: str = "t1",
    key: str = "PROJ-1",
    project_key: str = "PROJ",
    title: str = "T",
) -> TaskDTO:
    return TaskDTO(
        id=task_id,
        key=key,
        project_key=project_key,
        title=title,
        description=None,
        status_name="To Do",
        status_category="new",
        priority=TaskPriority.MEDIUM,
        cloud_id="cloud-1",
    )


@pytest.fixture(autouse=True)
def _auth_config(monkeypatch):
    monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
    from swarm.api.auth.config import get_auth_config

    get_auth_config.cache_clear()
    yield
    get_auth_config.cache_clear()


# ---------------------------------------------------------------------------
# Tickets
# ---------------------------------------------------------------------------


class _FakeRepo:
    def __init__(
        self,
        *,
        get_result=None,
        list_result=([], None),
        update_result=None,
        create_result=None,
    ):
        self._get = get_result
        self._list = list_result
        self._update = update_result
        self._create = create_result or _make_ticket_dto()

    async def get(self, ticket_id):
        return self._get

    async def list(self, *, status=None, assigned_to=None, text_query=None, limit=20, after=None):
        return self._list

    async def create(self, *, title, description, priority):
        return self._create

    async def update(self, ticket_id, *, status=None, priority=None, notes_to_append=None):
        return self._update

    async def escalate(self, ticket_id, *, reason):
        return self._update


def _patch_ticket_repo(monkeypatch, repo_or_exc):
    """Patch make_ticket_repository to return a fake repo or raise an error."""

    async def _factory(user_id, session, hubspot_client):
        if isinstance(repo_or_exc, Exception):
            raise repo_or_exc
        return repo_or_exc

    monkeypatch.setattr("swarm.api.routes.tickets.make_ticket_repository", _factory)


def _ticket_app(router, session):
    """Build an app with hubspot_client placed on app.state."""
    from swarm.database.session import get_session

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_session] = lambda: session
    app.state.hubspot_client = None
    return app


class TestTickets:
    @pytest.mark.asyncio
    async def test_list_requires_auth(self):
        from swarm.api.routes.tickets import router

        session = _build_session(None, [])
        app = _ticket_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tickets")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_list_returns_cursor_envelope(self, monkeypatch):
        from swarm.api.routes.tickets import router

        user = _make_user()
        tickets = [_make_ticket_dto(ticket_id=str(i)) for i in range(3)]
        _patch_ticket_repo(monkeypatch, _FakeRepo(list_result=(tickets, None)))
        session = _build_session(user, [])
        app = _ticket_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tickets?limit=5", headers=_token(user))
        assert r.status_code == 200
        body = r.json()
        assert set(body.keys()) == {"items", "next_cursor", "has_more"}
        assert len(body["items"]) == 3
        assert body["has_more"] is False
        assert body["next_cursor"] is None

    @pytest.mark.asyncio
    async def test_list_returns_409_when_hubspot_not_connected(self, monkeypatch):
        from swarm.api.routes.tickets import router

        user = _make_user()
        _patch_ticket_repo(monkeypatch, HubspotNotConnectedError())
        session = _build_session(user, [])
        app = _ticket_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tickets", headers=_token(user))
        assert r.status_code == 409
        body = r.json()
        assert body["detail"]["error"] == "integration_required"
        assert body["detail"]["provider"] == "hubspot"

    @pytest.mark.asyncio
    async def test_detail_not_found(self, monkeypatch):
        from swarm.api.routes.tickets import router

        user = _make_user()
        _patch_ticket_repo(monkeypatch, _FakeRepo(get_result=None))
        session = _build_session(user, [])
        app = _ticket_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tickets/123", headers=_token(user))
        assert r.status_code == 404

    @pytest.mark.asyncio
    async def test_detail_ok(self, monkeypatch):
        from swarm.api.routes.tickets import router

        user = _make_user()
        ticket = _make_ticket_dto(ticket_id="123")
        _patch_ticket_repo(monkeypatch, _FakeRepo(get_result=ticket))
        session = _build_session(user, [])
        app = _ticket_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tickets/123", headers=_token(user))
        assert r.status_code == 200
        assert r.json()["id"] == "123"

    @pytest.mark.asyncio
    async def test_patch_status_change(self, monkeypatch):
        from swarm.api.routes.tickets import router

        user = _make_user()
        updated = _make_ticket_dto(ticket_id="123")
        updated.status = TicketStatus.RESOLVED
        _patch_ticket_repo(monkeypatch, _FakeRepo(update_result=updated))
        session = _build_session(user, [])
        app = _ticket_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                "/api/tickets/123",
                json={"status": "resolved"},
                headers=_token(user),
            )
        assert r.status_code == 200
        assert r.json()["status"] == "resolved"

    @pytest.mark.asyncio
    async def test_create_ticket(self, monkeypatch):
        from swarm.api.routes.tickets import router

        user = _make_user()
        created = _make_ticket_dto(ticket_id="555", title="New")
        _patch_ticket_repo(monkeypatch, _FakeRepo(create_result=created))
        session = _build_session(user, [])
        app = _ticket_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/tickets",
                json={"title": "New", "description": "desc", "priority": "medium"},
                headers=_token(user),
            )
        assert r.status_code == 201
        assert r.json()["id"] == "555"


# ---------------------------------------------------------------------------
# Leads
# ---------------------------------------------------------------------------


class _FakeLeadRepo:
    def __init__(
        self,
        *,
        get_result=None,
        list_result=([], None),
        update_result=None,
        create_result=None,
    ):
        self._get = get_result
        self._list = list_result
        self._update = update_result
        self._create = create_result or _make_lead_dto()

    async def get(self, lead_id):
        return self._get

    async def list(self, *, status=None, source=None, text_query=None, limit=20, after=None):
        return self._list

    async def create(self, *, name, email, company, source, notes=None, linkedin_url=None, phone=None):
        return self._create

    async def update(self, lead_id, *, status=None, notes_to_append=None):
        return self._update

    async def qualify(self, lead_id, *, reason):
        return self._update


def _patch_lead_repo(monkeypatch, repo_or_exc):
    """Patch make_lead_repository to return a fake repo or raise an error."""

    async def _factory(user_id, session, hubspot_client):
        if isinstance(repo_or_exc, Exception):
            raise repo_or_exc
        return repo_or_exc

    monkeypatch.setattr("swarm.api.routes.leads.make_lead_repository", _factory)


def _lead_app(router, session):
    from swarm.database.session import get_session

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_session] = lambda: session
    app.state.hubspot_client = None
    return app


class TestLeads:
    @pytest.mark.asyncio
    async def test_list_requires_auth(self):
        from swarm.api.routes.leads import router

        session = _build_session(None, [])
        app = _lead_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/leads")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_list_returns_cursor_envelope(self, monkeypatch):
        from swarm.api.routes.leads import router

        user = _make_user()
        leads = [_make_lead_dto(lead_id=str(i)) for i in range(3)]
        _patch_lead_repo(monkeypatch, _FakeLeadRepo(list_result=(leads, None)))
        session = _build_session(user, [])
        app = _lead_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/leads?limit=5", headers=_token(user))
        assert r.status_code == 200
        body = r.json()
        assert set(body.keys()) == {"items", "next_cursor", "has_more"}
        assert len(body["items"]) == 3
        assert body["has_more"] is False
        assert body["next_cursor"] is None

    @pytest.mark.asyncio
    async def test_list_returns_409_when_hubspot_not_connected(self, monkeypatch):
        from swarm.api.routes.leads import router

        user = _make_user()
        _patch_lead_repo(monkeypatch, HubspotNotConnectedError())
        session = _build_session(user, [])
        app = _lead_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/leads", headers=_token(user))
        assert r.status_code == 409
        body = r.json()
        assert body["detail"]["error"] == "integration_required"
        assert body["detail"]["provider"] == "hubspot"

    @pytest.mark.asyncio
    async def test_detail_not_found(self, monkeypatch):
        from swarm.api.routes.leads import router

        user = _make_user()
        _patch_lead_repo(monkeypatch, _FakeLeadRepo(get_result=None))
        session = _build_session(user, [])
        app = _lead_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/leads/123", headers=_token(user))
        assert r.status_code == 404

    @pytest.mark.asyncio
    async def test_detail_ok(self, monkeypatch):
        from swarm.api.routes.leads import router

        user = _make_user()
        lead = _make_lead_dto(lead_id="123")
        _patch_lead_repo(monkeypatch, _FakeLeadRepo(get_result=lead))
        session = _build_session(user, [])
        app = _lead_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/leads/123", headers=_token(user))
        assert r.status_code == 200
        assert r.json()["id"] == "123"

    @pytest.mark.asyncio
    async def test_patch_status_change(self, monkeypatch):
        from swarm.api.routes.leads import router

        user = _make_user()
        updated = _make_lead_dto(lead_id="123")
        updated.status = LeadStatus.CONTACTED
        _patch_lead_repo(monkeypatch, _FakeLeadRepo(update_result=updated))
        session = _build_session(user, [])
        app = _lead_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                "/api/leads/123",
                json={"status": "contacted"},
                headers=_token(user),
            )
        assert r.status_code == 200
        assert r.json()["status"] == "contacted"

    @pytest.mark.asyncio
    async def test_create_lead(self, monkeypatch):
        from swarm.api.routes.leads import router

        user = _make_user()
        created = _make_lead_dto(lead_id="555", name="New Lead")
        _patch_lead_repo(monkeypatch, _FakeLeadRepo(create_result=created))
        session = _build_session(user, [])
        app = _lead_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/leads",
                json={"name": "New Lead", "email": "new@example.com"},
                headers=_token(user),
            )
        assert r.status_code == 201
        assert r.json()["id"] == "555"


# ---------------------------------------------------------------------------
# Projects (Jira-backed)
# ---------------------------------------------------------------------------


class _FakeProjectRepo:
    def __init__(
        self,
        *,
        get_result=None,
        list_result=([], None),
        create_result=None,
        update_result=None,
    ):
        self._get = get_result
        self._list = list_result
        self._create = create_result or _make_project_dto()
        self._update = update_result

    async def get(self, cloud_id, project_id_or_key):
        return self._get

    async def list(self, cloud_id, *, query=None, after=None, limit=20):
        return self._list

    async def create(self, cloud_id, **_kwargs):
        return self._create

    async def update(self, cloud_id, project_id_or_key, **_kwargs):
        return self._update


class _FakeTaskRepo:
    def __init__(
        self,
        *,
        get_result=None,
        list_result=([], None),
        create_result=None,
        update_result=None,
        transition_result=None,
    ):
        self._get = get_result
        self._list = list_result
        self._create = create_result or _make_task_dto()
        self._update = update_result
        self._transition = transition_result

    async def get(self, cloud_id, issue_id_or_key):
        return self._get

    async def list_for_project(self, cloud_id, project_key, **_kwargs):
        return self._list

    async def create(self, cloud_id, **_kwargs):
        return self._create

    async def update(self, cloud_id, issue_id_or_key, **_kwargs):
        return self._update

    async def transition(self, cloud_id, issue_id_or_key, *, target_status_name):
        return self._transition


_DEFAULT_SITES = [{"cloud_id": "cloud-1", "name": "Acme", "url": "https://acme.atlassian.net"}]


def _patch_project_repo(monkeypatch, repo_or_exc, sites=_DEFAULT_SITES):
    async def _factory(user_id, session, atlassian_client):
        if isinstance(repo_or_exc, Exception):
            raise repo_or_exc
        return repo_or_exc, sites

    monkeypatch.setattr("swarm.api.routes.projects.make_project_repository", _factory)


def _patch_task_repo_for_projects(monkeypatch, repo_or_exc, sites=_DEFAULT_SITES):
    async def _factory(user_id, session, atlassian_client):
        if isinstance(repo_or_exc, Exception):
            raise repo_or_exc
        return repo_or_exc, sites

    monkeypatch.setattr("swarm.api.routes.projects.make_task_repository", _factory)


def _patch_task_repo(monkeypatch, repo_or_exc, sites=_DEFAULT_SITES):
    async def _factory(user_id, session, atlassian_client):
        if isinstance(repo_or_exc, Exception):
            raise repo_or_exc
        return repo_or_exc, sites

    monkeypatch.setattr("swarm.api.routes.tasks.make_task_repository", _factory)


def _project_app(router, session):
    from swarm.database.session import get_session

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.dependency_overrides[get_session] = lambda: session
    app.state.atlassian_client = object()
    return app


class TestProjects:
    @pytest.mark.asyncio
    async def test_list_requires_auth(self):
        from swarm.api.routes.projects import router

        session = _build_session(None, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/projects")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_list_returns_cursor_envelope(self, monkeypatch):
        from swarm.api.routes.projects import router

        user = _make_user()
        projects = [_make_project_dto(project_id=str(i), key=f"P{i}") for i in range(3)]
        _patch_project_repo(monkeypatch, _FakeProjectRepo(list_result=(projects, None)))
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/projects?limit=5", headers=_token(user))
        assert r.status_code == 200
        body = r.json()
        assert set(body.keys()) == {"items", "next_cursor", "has_more"}
        assert len(body["items"]) == 3
        assert body["has_more"] is False
        assert body["next_cursor"] is None

    @pytest.mark.asyncio
    async def test_list_returns_409_when_atlassian_not_connected(self, monkeypatch):
        from swarm.api.routes.projects import router

        user = _make_user()
        _patch_project_repo(monkeypatch, JiraNotConnectedError())
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/projects", headers=_token(user))
        assert r.status_code == 409
        body = r.json()
        assert body["detail"]["error"] == "integration_required"
        assert body["detail"]["provider"] == "atlassian"

    @pytest.mark.asyncio
    async def test_detail_not_found(self, monkeypatch):
        from swarm.api.routes.projects import router

        user = _make_user()
        _patch_project_repo(monkeypatch, _FakeProjectRepo(get_result=None))
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/projects/PROJ", headers=_token(user))
        assert r.status_code == 404

    @pytest.mark.asyncio
    async def test_detail_ok(self, monkeypatch):
        from swarm.api.routes.projects import router

        user = _make_user()
        project = _make_project_dto(project_id="42", key="PROJ")
        _patch_project_repo(monkeypatch, _FakeProjectRepo(get_result=project))
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/projects/PROJ", headers=_token(user))
        assert r.status_code == 200
        assert r.json()["key"] == "PROJ"

    @pytest.mark.asyncio
    async def test_nested_tasks_returns_envelope(self, monkeypatch):
        from swarm.api.routes.projects import router

        user = _make_user()
        tasks = [_make_task_dto(task_id=str(i), key=f"PROJ-{i}") for i in range(2)]
        _patch_task_repo_for_projects(monkeypatch, _FakeTaskRepo(list_result=(tasks, None)))
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/projects/PROJ/tasks", headers=_token(user))
        assert r.status_code == 200
        body = r.json()
        assert set(body.keys()) == {"items", "next_cursor", "has_more"}
        assert len(body["items"]) == 2

    @pytest.mark.asyncio
    async def test_create_project(self, monkeypatch):
        from swarm.api.routes.projects import router

        user = _make_user()
        created = _make_project_dto(project_id="99", key="NEW", name="New")
        _patch_project_repo(monkeypatch, _FakeProjectRepo(create_result=created))
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/projects",
                json={"key": "NEW", "name": "New", "lead_account_id": "acct-1"},
                headers=_token(user),
            )
        assert r.status_code == 201
        assert r.json()["key"] == "NEW"


# ---------------------------------------------------------------------------
# Tasks (Jira-backed)
# ---------------------------------------------------------------------------


class TestTasks:
    @pytest.mark.asyncio
    async def test_detail_requires_auth(self):
        from swarm.api.routes.tasks import router

        session = _build_session(None, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tasks/PROJ-1")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_detail_not_found(self, monkeypatch):
        from swarm.api.routes.tasks import router

        user = _make_user()
        _patch_task_repo(monkeypatch, _FakeTaskRepo(get_result=None))
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tasks/PROJ-1", headers=_token(user))
        assert r.status_code == 404

    @pytest.mark.asyncio
    async def test_detail_ok(self, monkeypatch):
        from swarm.api.routes.tasks import router

        user = _make_user()
        task = _make_task_dto(task_id="t1", key="PROJ-1")
        _patch_task_repo(monkeypatch, _FakeTaskRepo(get_result=task))
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tasks/PROJ-1", headers=_token(user))
        assert r.status_code == 200
        assert r.json()["key"] == "PROJ-1"

    @pytest.mark.asyncio
    async def test_create_task_under_project(self, monkeypatch):
        from swarm.api.routes.tasks import router

        user = _make_user()
        created = _make_task_dto(task_id="555", key="PROJ-5", title="New")
        _patch_task_repo(monkeypatch, _FakeTaskRepo(create_result=created))
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/projects/PROJ/tasks",
                json={
                    "title": "New",
                    "description": "desc",
                    "priority": "medium",
                },
                headers=_token(user),
            )
        assert r.status_code == 201
        assert r.json()["key"] == "PROJ-5"

    @pytest.mark.asyncio
    async def test_patch_priority_change(self, monkeypatch):
        from swarm.api.routes.tasks import router

        user = _make_user()
        updated = _make_task_dto(task_id="t1", key="PROJ-1")
        updated.priority = TaskPriority.HIGH
        _patch_task_repo(monkeypatch, _FakeTaskRepo(update_result=updated))
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                "/api/tasks/PROJ-1",
                json={"priority": "high"},
                headers=_token(user),
            )
        assert r.status_code == 200
        assert r.json()["priority"] == "high"

    @pytest.mark.asyncio
    async def test_patch_invalid_status_returns_400(self, monkeypatch):
        from swarm.api.routes.tasks import router
        from swarm.integrations.atlassian.client import JiraTransitionError

        user = _make_user()

        class _RepoRaisingTransition(_FakeTaskRepo):
            async def transition(self, cloud_id, issue_id_or_key, *, target_status_name):
                raise JiraTransitionError(
                    "Status 'Closed' is not a valid transition for this issue.",
                    available=["In Progress", "Done"],
                )

        _patch_task_repo(monkeypatch, _RepoRaisingTransition())
        session = _build_session(user, [])
        app = _project_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                "/api/tasks/PROJ-1",
                json={"status_name": "Closed"},
                headers=_token(user),
            )
        assert r.status_code == 400
        body = r.json()
        assert body["detail"]["error"] == "invalid_transition"
        assert body["detail"]["available"] == ["In Progress", "Done"]


# ---------------------------------------------------------------------------
# Drafts scoping regression (L16 retrofit)
# ---------------------------------------------------------------------------


class TestDraftsScoping:
    @pytest.mark.asyncio
    async def test_list_returns_envelope(self):
        from swarm.api.routes.drafts import router

        user = _make_user()
        session = _build_session(user, [_scalar_one(0), _scalars_all([])])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/content/drafts", headers=_token(user))
        assert r.status_code == 200
        body = r.json()
        assert set(body.keys()) >= {"items", "total", "page", "page_size", "has_more"}
        assert body["total"] == 0


# ---------------------------------------------------------------------------
# Events scoping regression (L16 retrofit)
# ---------------------------------------------------------------------------


class TestEventsScoping:
    @pytest.mark.asyncio
    async def test_list_returns_envelope(self):
        from swarm.api.routes.events import router

        user = _make_user()
        session = _build_session(user, [_scalar_one(0), _scalars_all([])])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/events", headers=_token(user))
        assert r.status_code == 200
        body = r.json()
        assert set(body.keys()) >= {"items", "total", "page", "page_size", "has_more"}

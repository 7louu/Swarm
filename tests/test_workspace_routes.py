"""Tests for the workspace list/detail/update routes.

Covers:
- Owner-based scoping (regular user cannot read another user's rows; admin can).
- Pagination envelope shape returned by list endpoints.
- Admin-only reassignment rule on PATCH (tickets / tasks).
- Nested projects -> tasks visibility check (project-level 404 short-circuits).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.auth.security import create_access_token, hash_password
from swarm.database.models.lead import Lead, LeadSource, LeadStatus
from swarm.database.models.project import Project, ProjectStatus
from swarm.database.models.task import Task, TaskPriority, TaskStatus
from swarm.database.models.ticket import Ticket, TicketPriority, TicketStatus
from swarm.database.models.user import User, UserRole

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


def _make_ticket(owner_id: uuid.UUID, *, title: str = "T") -> Ticket:
    return Ticket(
        id=uuid.uuid4(),
        owner_id=owner_id,
        title=title,
        description=None,
        status=TicketStatus.OPEN,
        priority=TicketPriority.MEDIUM,
        assigned_to=None,
        due_date=None,
        tags=[],
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_lead(owner_id: uuid.UUID) -> Lead:
    return Lead(
        id=uuid.uuid4(),
        owner_id=owner_id,
        name="Jane Doe",
        email="jane@example.com",
        company=None,
        status=LeadStatus.NEW,
        source=LeadSource.OTH,
        notes=None,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_project(owner_id: uuid.UUID) -> Project:
    return Project(
        id=uuid.uuid4(),
        owner_id=owner_id,
        name="P",
        description=None,
        status=ProjectStatus.ACTIVE,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_task(owner_id: uuid.UUID, project_id: uuid.UUID | None = None) -> Task:
    return Task(
        id=uuid.uuid4(),
        owner_id=owner_id,
        project_id=project_id or uuid.uuid4(),
        title="T",
        description=None,
        status=TaskStatus.TODO,
        priority=TaskPriority.MEDIUM,
        assigned_to=None,
        due_date=None,
        created_at=_NOW,
        updated_at=_NOW,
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


class TestTickets:
    @pytest.mark.asyncio
    async def test_list_requires_auth(self):
        from swarm.api.routes.tickets import router

        session = _build_session(None, [])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tickets")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_list_returns_pagination_envelope(self):
        from swarm.api.routes.tickets import router

        user = _make_user()
        tickets = [_make_ticket(user.id) for _ in range(3)]
        # Regular user: auth -> count -> list (no owner-map call).
        session = _build_session(user, [_scalar_one(3), _scalars_all(tickets)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tickets?page=1&page_size=5", headers=_token(user))
        assert r.status_code == 200
        body = r.json()
        assert set(body.keys()) >= {"items", "total", "page", "page_size", "has_more"}
        assert body["total"] == 3
        assert body["page"] == 1
        assert body["page_size"] == 5
        assert body["has_more"] is False
        assert len(body["items"]) == 3
        # Non-admin never sees owner embedding.
        assert all(item.get("owner") is None for item in body["items"])

    @pytest.mark.asyncio
    async def test_admin_list_includes_owner_summary(self):
        from swarm.api.routes.tickets import router

        admin = _make_user(role=UserRole.ADMIN)
        other_owner = _make_user()
        tickets = [_make_ticket(other_owner.id)]
        session = _build_session(
            admin,
            [
                _scalar_one(1),
                _scalars_all(tickets),
                _scalars_all([other_owner]),  # build_owner_map
            ],
        )
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/tickets", headers=_token(admin))
        assert r.status_code == 200
        body = r.json()
        assert body["items"][0]["owner"]["id"] == str(other_owner.id)
        assert body["items"][0]["owner"]["email"] == other_owner.email

    @pytest.mark.asyncio
    async def test_detail_cross_user_returns_404(self):
        from swarm.api.routes.tickets import router

        user = _make_user()
        other = _make_user()
        ticket = _make_ticket(other.id)
        session = _build_session(user, [_scalars_first(ticket)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/tickets/{ticket.id}", headers=_token(user))
        assert r.status_code == 404

    @pytest.mark.asyncio
    async def test_detail_owner_allowed(self):
        from swarm.api.routes.tickets import router

        user = _make_user()
        ticket = _make_ticket(user.id)
        session = _build_session(user, [_scalars_first(ticket)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/tickets/{ticket.id}", headers=_token(user))
        assert r.status_code == 200
        assert r.json()["id"] == str(ticket.id)

    @pytest.mark.asyncio
    async def test_patch_reassign_forbidden_for_user(self):
        from swarm.api.routes.tickets import router

        user = _make_user()
        ticket = _make_ticket(user.id)
        session = _build_session(user, [_scalars_first(ticket)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/tickets/{ticket.id}",
                json={"assigned_to": "other@example.com"},
                headers=_token(user),
            )
        assert r.status_code == 403

    @pytest.mark.asyncio
    async def test_patch_reassign_admin_allowed(self):
        from swarm.api.routes.tickets import router

        admin = _make_user(role=UserRole.ADMIN)
        ticket = _make_ticket(uuid.uuid4())
        session = _build_session(
            admin,
            [
                _scalars_first(ticket),
                _scalars_all([admin]),  # owner_map lookup after commit
            ],
        )
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/tickets/{ticket.id}",
                json={"assigned_to": "someone@example.com"},
                headers=_token(admin),
            )
        assert r.status_code == 200
        assert r.json()["assigned_to"] == "someone@example.com"

    @pytest.mark.asyncio
    async def test_patch_owner_status_change(self):
        from swarm.api.routes.tickets import router

        user = _make_user()
        ticket = _make_ticket(user.id)
        session = _build_session(user, [_scalars_first(ticket)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/tickets/{ticket.id}",
                json={"status": "resolved"},
                headers=_token(user),
            )
        assert r.status_code == 200
        assert r.json()["status"] == "resolved"

    @pytest.mark.asyncio
    async def test_patch_appends_notes(self):
        from swarm.api.routes.tickets import router

        user = _make_user()
        ticket = _make_ticket(user.id)
        ticket.description = "initial"
        session = _build_session(user, [_scalars_first(ticket)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/tickets/{ticket.id}",
                json={"notes_to_append": "more"},
                headers=_token(user),
            )
        assert r.status_code == 200
        assert r.json()["description"] == "initial\n\nmore"


# ---------------------------------------------------------------------------
# Leads
# ---------------------------------------------------------------------------


class TestLeads:
    @pytest.mark.asyncio
    async def test_list_requires_auth(self):
        from swarm.api.routes.leads import router

        session = _build_session(None, [])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/leads")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_list_returns_envelope(self):
        from swarm.api.routes.leads import router

        user = _make_user()
        leads = [_make_lead(user.id)]
        session = _build_session(user, [_scalar_one(1), _scalars_all(leads)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/leads", headers=_token(user))
        assert r.status_code == 200
        body = r.json()
        assert body["total"] == 1
        assert body["items"][0]["email"] == "jane@example.com"

    @pytest.mark.asyncio
    async def test_detail_cross_user_404(self):
        from swarm.api.routes.leads import router

        user = _make_user()
        other = _make_user()
        lead = _make_lead(other.id)
        session = _build_session(user, [_scalars_first(lead)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/leads/{lead.id}", headers=_token(user))
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Projects (+ nested tasks)
# ---------------------------------------------------------------------------


class TestProjects:
    @pytest.mark.asyncio
    async def test_list_requires_auth(self):
        from swarm.api.routes.projects import router

        session = _build_session(None, [])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/projects")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_nested_tasks_project_404_for_non_owner(self):
        """If the user cannot see the project, they must not see its tasks."""
        from swarm.api.routes.projects import router

        user = _make_user()
        other = _make_user()
        project = _make_project(other.id)
        # First execute after auth fetches the project; scope filter on
        # owner_id means the query returns nothing for non-admins.
        session = _build_session(user, [_scalars_first(None)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/projects/{project.id}/tasks", headers=_token(user))
        assert r.status_code == 404

    @pytest.mark.asyncio
    async def test_detail_cross_user_404(self):
        from swarm.api.routes.projects import router

        user = _make_user()
        other = _make_user()
        project = _make_project(other.id)
        session = _build_session(user, [_scalars_first(project)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/projects/{project.id}", headers=_token(user))
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------


class TestTasks:
    @pytest.mark.asyncio
    async def test_detail_requires_auth(self):
        from swarm.api.routes.tasks import router

        session = _build_session(None, [])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/tasks/{uuid.uuid4()}")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_detail_cross_user_404(self):
        from swarm.api.routes.tasks import router

        user = _make_user()
        other = _make_user()
        task = _make_task(other.id)
        session = _build_session(user, [_scalars_first(task)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/tasks/{task.id}", headers=_token(user))
        assert r.status_code == 404

    @pytest.mark.asyncio
    async def test_patch_reassign_forbidden_for_user(self):
        from swarm.api.routes.tasks import router

        user = _make_user()
        task = _make_task(user.id)
        session = _build_session(user, [_scalars_first(task)])
        app = _build_app(router, session)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/tasks/{task.id}",
                json={"assigned_to": "x@example.com"},
                headers=_token(user),
            )
        assert r.status_code == 403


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

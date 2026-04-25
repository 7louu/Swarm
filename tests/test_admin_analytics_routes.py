from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from swarm.api.routes.admin import router as admin_router
from swarm.database.models.user import AuthProvider, User, UserRole

_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


@pytest.fixture(autouse=True)
def _clear_analytics_cache():
    """Reset the in-process analytics TTL cache between tests so each test
    sees fresh database results from its own mocks."""
    from swarm.api.routes.admin import _analytics_cache

    _analytics_cache.clear()
    yield
    _analytics_cache.clear()


def _make_user(role: UserRole = UserRole.ADMIN, email: str = "admin@example.com") -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        password_hash="hash",
        display_name=email.split("@")[0],
        role=role,
        is_active=True,
        email_verified=True,
        auth_provider=AuthProvider.LOCAL,
        avatar_seed=email,
        avatar_style="pixel",
        deleted_at=None,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _build_app() -> FastAPI:
    app = FastAPI()
    app.include_router(admin_router, prefix="/api")
    return app


def _override_admin(app: FastAPI, session, current_user: User) -> None:
    from swarm.api.auth.dependencies import (
        get_current_user,
        require_admin,
        require_super_admin,
    )
    from swarm.database.session import get_session as db_get_session

    async def _fake_get_session():
        yield session

    app.dependency_overrides[db_get_session] = _fake_get_session
    app.dependency_overrides[require_admin] = lambda: current_user
    app.dependency_overrides[get_current_user] = lambda: current_user
    app.dependency_overrides[require_super_admin] = lambda: current_user


def _override_non_admin(app: FastAPI, session, current_user: User) -> None:
    from swarm.api.auth.dependencies import (
        get_current_user,
        require_admin,
        require_super_admin,
    )
    from swarm.database.session import get_session as db_get_session

    async def _fake_get_session():
        yield session

    async def _deny_admin():
        raise HTTPException(status_code=403, detail="Admin required")

    app.dependency_overrides[db_get_session] = _fake_get_session
    app.dependency_overrides[require_admin] = _deny_admin
    app.dependency_overrides[require_super_admin] = _deny_admin
    app.dependency_overrides[get_current_user] = lambda: current_user


def _scalar_result(value: object) -> MagicMock:
    m = MagicMock()
    m.scalar_one.return_value = value
    return m


def _rows_result(rows: list) -> MagicMock:
    m = MagicMock()
    m.all.return_value = rows
    return m


# ---------------------------------------------------------------------------
# Auth gating
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_overview_forbidden_for_regular_user():
    session = AsyncMock()
    user = _make_user(role=UserRole.USER, email="user@example.com")
    app = _build_app()
    _override_non_admin(app, session, user)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/overview")
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_overview_returns_kpis():
    session = AsyncMock()
    session.execute.side_effect = [
        _scalar_result(12),  # users_total
        _scalar_result(5),  # users_active_7d
        _scalar_result(120),  # messages_7d
        _scalar_result(40),  # tool_calls_7d
        _scalar_result(3),  # open_tickets
        _scalar_result(2),  # pending_drafts
    ]
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/overview")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {
        "users_total": 12,
        "users_active_7d": 5,
        "messages_7d": 120,
        "tool_calls_7d": 40,
        "open_tickets": 3,
        "pending_drafts": 2,
    }


# ---------------------------------------------------------------------------
# Messages series
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_messages_series_groups_and_sorts():
    session = AsyncMock()
    rows = [
        MagicMock(day=date(2024, 1, 1), agent="router", count=10),
        MagicMock(day=date(2024, 1, 1), agent="sales", count=4),
        MagicMock(day=date(2024, 1, 2), agent="router", count=7),
    ]
    session.execute.return_value = _rows_result(rows)
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/messages?window=7d")
    assert resp.status_code == 200
    body = resp.json()
    assert body["window"] == "7d"
    assert body["agents"] == ["router", "sales"]
    assert body["points"] == [
        {"day": "2024-01-01", "agent": "router", "count": 10},
        {"day": "2024-01-01", "agent": "sales", "count": 4},
        {"day": "2024-01-02", "agent": "router", "count": 7},
    ]


@pytest.mark.asyncio
async def test_messages_series_invalid_window():
    session = AsyncMock()
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/messages?window=90d")
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_tools_returns_aggregates():
    session = AsyncMock()
    rows = [
        MagicMock(tool_name="search_web", total=10, success=8, avg_latency=120),
        MagicMock(tool_name="send_email", total=4, success=4, avg_latency=300),
    ]
    session.execute.return_value = _rows_result(rows)
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/tools?window=30d")
    assert resp.status_code == 200
    body = resp.json()
    assert body["window"] == "30d"
    assert body["tools"][0] == {
        "tool_name": "search_web",
        "total": 10,
        "success": 8,
        "failure": 2,
        "success_rate": 0.8,
        "avg_latency_ms": 120,
    }
    assert body["tools"][1]["failure"] == 0
    assert body["tools"][1]["success_rate"] == 1.0


@pytest.mark.asyncio
async def test_tools_handles_empty():
    session = AsyncMock()
    session.execute.return_value = _rows_result([])
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/tools")
    assert resp.status_code == 200
    assert resp.json() == {"window": "7d", "tools": []}


# ---------------------------------------------------------------------------
# Artifacts
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_artifacts_returns_breakdowns():
    session = AsyncMock()
    session.execute.side_effect = [
        _rows_result(
            [
                MagicMock(status="open", count=3),
                MagicMock(status="resolved", count=5),
            ]
        ),
        _rows_result([MagicMock(status="new", count=2)]),
        _rows_result([MagicMock(status="pending_approval", count=1)]),
        _rows_result([MagicMock(status="active", count=4)]),
    ]
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/artifacts")
    assert resp.status_code == 200
    body = resp.json()
    entities = [b["entity"] for b in body["breakdowns"]]
    assert entities == ["tickets", "leads", "drafts", "projects"]
    tickets = body["breakdowns"][0]
    assert tickets["items"] == [
        {"status": "open", "count": 3},
        {"status": "resolved", "count": 5},
    ]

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


def _build_app(redis_store: AsyncMock | None = None) -> FastAPI:
    app = FastAPI()
    app.include_router(admin_router, prefix="/api")
    if redis_store is None:
        redis_store = AsyncMock()
        redis_store.count_active_sessions = AsyncMock(return_value=0)
    app.state.redis_store = redis_store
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
async def test_overview_returns_platform_kpis():
    session = AsyncMock()
    session.execute.side_effect = [
        _scalar_result(20),  # users_total
        _scalar_result(3),  # new_users_7d
        _scalar_result(4),  # dau
        _scalar_result(8),  # wau
        _scalar_result(15),  # mau
        _scalar_result(50),  # tool_total_7d
        _scalar_result(45),  # tool_success_7d
        _scalar_result(10),  # hubspot_users
        _scalar_result(5),  # jira_users
        _scalar_result(8),  # linkedin_users
    ]
    redis_store = AsyncMock()
    redis_store.count_active_sessions = AsyncMock(return_value=7)
    app = _build_app(redis_store=redis_store)
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/overview")
    assert resp.status_code == 200
    body = resp.json()
    assert body == {
        "users_total": 20,
        "new_users_7d": 3,
        "dau": 4,
        "wau": 8,
        "mau": 15,
        "active_sessions": 7,
        "tool_error_rate": round(1 - 45 / 50, 4),
        "integration_adoption": {
            "hubspot_pct": round(10 / 20, 4),
            "jira_pct": round(5 / 20, 4),
            "linkedin_pct": round(8 / 20, 4),
        },
    }


@pytest.mark.asyncio
async def test_overview_handles_zero_users_and_tools():
    session = AsyncMock()
    session.execute.side_effect = [
        _scalar_result(0),  # users_total
        _scalar_result(0),  # new_users_7d
        _scalar_result(0),  # dau
        _scalar_result(0),  # wau
        _scalar_result(0),  # mau
        _scalar_result(0),  # tool_total_7d
        _scalar_result(0),  # tool_success_7d
        _scalar_result(0),  # hubspot_users
        _scalar_result(0),  # jira_users
        _scalar_result(0),  # linkedin_users
    ]
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/overview")
    assert resp.status_code == 200
    body = resp.json()
    assert body["tool_error_rate"] == 0.0
    assert body["integration_adoption"] == {
        "hubspot_pct": 0.0,
        "jira_pct": 0.0,
        "linkedin_pct": 0.0,
    }
    assert body["active_sessions"] == 0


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
    latency_rows = [
        MagicMock(day=date(2024, 1, 1), avg_latency=200),
        MagicMock(day=date(2024, 1, 2), avg_latency=350),
    ]
    session.execute.side_effect = [
        _rows_result(rows),
        _rows_result(latency_rows),
    ]
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/messages?window=7d")
    assert resp.status_code == 200
    body = resp.json()
    assert body["window"] == "7d"
    assert body["agents"] == ["router", "sales"]
    assert body["total_turns"] == 21
    assert body["points"] == [
        {"day": "2024-01-01", "agent": "router", "count": 10, "avg_latency_ms": 200},
        {"day": "2024-01-01", "agent": "sales", "count": 4, "avg_latency_ms": 200},
        {"day": "2024-01-02", "agent": "router", "count": 7, "avg_latency_ms": 350},
    ]


@pytest.mark.asyncio
async def test_messages_series_accepts_90d_window():
    session = AsyncMock()
    session.execute.side_effect = [_rows_result([]), _rows_result([])]
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/messages?window=90d")
    assert resp.status_code == 200
    body = resp.json()
    assert body["window"] == "90d"
    assert body["total_turns"] == 0


@pytest.mark.asyncio
async def test_messages_series_invalid_window():
    session = AsyncMock()
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/messages?window=180d")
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
# Artifacts endpoint removed (M28). Confirm route is no longer registered.
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_artifacts_endpoint_removed():
    session = AsyncMock()
    app = _build_app()
    _override_admin(app, session, _make_user())
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/admin/analytics/artifacts")
    assert resp.status_code == 404

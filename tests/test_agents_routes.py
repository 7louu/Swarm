"""Tests for /api/agents/profiles."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.agents.tool_registry import ToolRegistry
from swarm.api.auth.security import create_access_token, hash_password
from swarm.database.models.user import User, UserRole

TEST_SECRET = "a" * 32
_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user() -> User:
    return User(
        id=uuid.uuid4(),
        email="user@example.com",
        password_hash=hash_password("testpassword"),
        display_name=None,
        role=UserRole.USER,
        is_active=True,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _mock_auth_session(user: User) -> AsyncMock:
    auth_result = MagicMock()
    auth_result.scalars.return_value.first.return_value = user
    session = AsyncMock()
    session.execute = AsyncMock(return_value=auth_result)
    return session


@pytest.fixture(autouse=True)
def _mock_auth_config(monkeypatch):
    monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
    from swarm.api.auth.config import get_auth_config

    get_auth_config.cache_clear()


@pytest.mark.asyncio
async def test_profiles_requires_auth():
    from swarm.api.routes.agents import router

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.state.tool_registry = ToolRegistry(session_factory=MagicMock())

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/api/agents/profiles")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_profiles_returns_four_user_facing_agents():
    from swarm.api.routes.agents import router
    from swarm.database.session import get_session

    user = _make_user()
    token = create_access_token(str(user.id), user.role.value)

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.state.tool_registry = ToolRegistry(session_factory=MagicMock())
    app.dependency_overrides[get_session] = lambda: _mock_auth_session(user)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/api/agents/profiles", headers=_auth_header(token))

    assert r.status_code == 200
    body = r.json()
    names = [a["name"] for a in body["agents"]]
    assert names == ["tech_support", "sales", "project_manager", "marketing"]
    # Each profile must have non-empty tools surfaced by ToolRegistry.describe_*
    for agent in body["agents"]:
        assert len(agent["tools"]) > 0
        assert all("name" in t and "description" in t for t in agent["tools"])
        assert len(agent["capabilities"]) > 0
        assert len(agent["sample_prompts"]) > 0
        # Without a feature_flag_service on app.state, agents default to enabled.
        assert agent["enabled"] is True


@pytest.mark.asyncio
async def test_profiles_reflect_feature_flag_state():
    from swarm.api.routes.agents import router
    from swarm.database.session import get_session

    user = _make_user()
    token = create_access_token(str(user.id), user.role.value)

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.state.tool_registry = ToolRegistry(session_factory=MagicMock())

    flag_service = MagicMock()
    flag_service.get_all = AsyncMock(
        return_value={
            "agent_tech_support": True,
            "agent_sales": False,
            "agent_project_manager": True,
            "agent_marketing": False,
        }
    )
    app.state.feature_flag_service = flag_service
    app.dependency_overrides[get_session] = lambda: _mock_auth_session(user)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/api/agents/profiles", headers=_auth_header(token))

    assert r.status_code == 200
    by_name = {a["name"]: a["enabled"] for a in r.json()["agents"]}
    assert by_name == {
        "tech_support": True,
        "sales": False,
        "project_manager": True,
        "marketing": False,
    }


@pytest.mark.asyncio
async def test_profiles_default_enabled_when_flag_service_fails():
    from swarm.api.routes.agents import router
    from swarm.database.session import get_session

    user = _make_user()
    token = create_access_token(str(user.id), user.role.value)

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.state.tool_registry = ToolRegistry(session_factory=MagicMock())

    flag_service = MagicMock()
    flag_service.get_all = AsyncMock(side_effect=RuntimeError("db down"))
    app.state.feature_flag_service = flag_service
    app.dependency_overrides[get_session] = lambda: _mock_auth_session(user)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/api/agents/profiles", headers=_auth_header(token))

    assert r.status_code == 200
    assert all(a["enabled"] is True for a in r.json()["agents"])

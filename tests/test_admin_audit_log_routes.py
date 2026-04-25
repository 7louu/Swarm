from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from swarm.api.routes.admin import router as admin_router
from swarm.database.models.audit_log import AuditLog
from swarm.database.models.user import AuthProvider, User, UserRole

_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user(role: UserRole = UserRole.SUPER_ADMIN, email: str = "super@example.com") -> User:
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


def _make_audit(action: str, actor_id: uuid.UUID, *, entity: str = "user") -> AuditLog:
    return AuditLog(
        id=uuid.uuid4(),
        actor_id=actor_id,
        action=action,
        entity_type=entity,
        entity_id=uuid.uuid4(),
        audit_metadata={"foo": "bar"},
        created_at=_NOW - timedelta(minutes=1),
    )


def _build_app() -> FastAPI:
    app = FastAPI()
    app.include_router(admin_router, prefix="/api")
    return app


def _override_super(app: FastAPI, session, current_user: User) -> None:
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
    app.dependency_overrides[require_super_admin] = lambda: current_user
    app.dependency_overrides[get_current_user] = lambda: current_user


def _override_admin_only(app: FastAPI, session, current_user: User) -> None:
    from swarm.api.auth.dependencies import (
        get_current_user,
        require_admin,
        require_super_admin,
    )
    from swarm.database.session import get_session as db_get_session

    async def _fake_get_session():
        yield session

    async def _deny_super():
        raise HTTPException(status_code=403, detail="Super admin required")

    app.dependency_overrides[db_get_session] = _fake_get_session
    app.dependency_overrides[require_admin] = lambda: current_user
    app.dependency_overrides[require_super_admin] = _deny_super
    app.dependency_overrides[get_current_user] = lambda: current_user


@pytest.mark.asyncio
async def test_audit_log_forbidden_for_admin():
    session = AsyncMock()
    user = _make_user(role=UserRole.ADMIN, email="admin@example.com")
    app = _build_app()
    _override_admin_only(app, session, user)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/super/audit-log")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_audit_log_returns_paginated_entries():
    session = AsyncMock()
    actor = _make_user()
    entries = [
        _make_audit("user.role_change", actor.id),
        _make_audit("flag.toggle", actor.id, entity="feature_flag"),
    ]

    count_result = MagicMock()
    count_result.scalar_one.return_value = 2
    rows_result = MagicMock()
    rows_result.all.return_value = [(entries[0], actor), (entries[1], actor)]
    session.execute.side_effect = [count_result, rows_result]

    app = _build_app()
    _override_super(app, session, actor)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/super/audit-log?page=1&page_size=50")

    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 50
    assert body["has_more"] is False
    assert len(body["items"]) == 2
    first = body["items"][0]
    assert first["action"] == "user.role_change"
    assert first["actor"]["email"] == actor.email
    assert first["actor"]["role"] == "super_admin"
    assert first["metadata"] == {"foo": "bar"}


@pytest.mark.asyncio
async def test_audit_log_handles_missing_actor():
    session = AsyncMock()
    actor = _make_user()
    entry = _make_audit("system.cleanup", uuid.uuid4())

    count_result = MagicMock()
    count_result.scalar_one.return_value = 1
    rows_result = MagicMock()
    rows_result.all.return_value = [(entry, None)]
    session.execute.side_effect = [count_result, rows_result]

    app = _build_app()
    _override_super(app, session, actor)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/super/audit-log")
    assert resp.status_code == 200
    body = resp.json()
    assert body["items"][0]["actor"] is None
    assert body["items"][0]["action"] == "system.cleanup"


@pytest.mark.asyncio
async def test_audit_log_filters_validate():
    session = AsyncMock()
    actor = _make_user()

    count_result = MagicMock()
    count_result.scalar_one.return_value = 0
    rows_result = MagicMock()
    rows_result.all.return_value = []
    session.execute.side_effect = [count_result, rows_result]

    app = _build_app()
    _override_super(app, session, actor)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get(f"/api/super/audit-log?action=user.role_change&entity_type=user&actor_id={actor.id}")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


@pytest.mark.asyncio
async def test_audit_log_invalid_actor_id_returns_422():
    session = AsyncMock()
    actor = _make_user()
    app = _build_app()
    _override_super(app, session, actor)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/super/audit-log?actor_id=not-a-uuid")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_audit_log_actions_returns_distinct_sorted():
    from swarm.api.routes import admin as admin_module

    admin_module._analytics_cache.clear()

    session = AsyncMock()
    actor = _make_user()

    rows_result = MagicMock()
    rows_result.all.return_value = [
        ("flag.toggle",),
        ("user.deactivate",),
        ("user.role_change",),
    ]
    session.execute.side_effect = [rows_result]

    app = _build_app()
    _override_super(app, session, actor)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/super/audit-log/actions")

    assert resp.status_code == 200
    assert resp.json() == {"actions": ["flag.toggle", "user.deactivate", "user.role_change"]}


@pytest.mark.asyncio
async def test_audit_log_actions_is_cached():
    from swarm.api.routes import admin as admin_module

    admin_module._analytics_cache.clear()

    session = AsyncMock()
    actor = _make_user()

    rows_result = MagicMock()
    rows_result.all.return_value = [("user.role_change",)]
    session.execute.side_effect = [rows_result]

    app = _build_app()
    _override_super(app, session, actor)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        first = await ac.get("/api/super/audit-log/actions")
        second = await ac.get("/api/super/audit-log/actions")

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    # Only one DB execute call thanks to the 60s cache.
    assert session.execute.call_count == 1


@pytest.mark.asyncio
async def test_audit_log_actions_forbidden_for_admin():
    session = AsyncMock()
    user = _make_user(role=UserRole.ADMIN, email="admin@example.com")
    app = _build_app()
    _override_admin_only(app, session, user)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.get("/api/super/audit-log/actions")
    assert resp.status_code == 403

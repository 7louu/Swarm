from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.routes.admin import router as admin_router
from swarm.database.models.audit_log import AuditLog
from swarm.database.models.user import AuthProvider, User, UserRole

_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user(
    role: UserRole = UserRole.USER,
    email: str = "user@example.com",
    is_active: bool = True,
    email_verified: bool = False,
    deleted_at: datetime | None = None,
) -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        password_hash="hash",
        display_name=email.split("@")[0],
        role=role,
        is_active=is_active,
        email_verified=email_verified,
        auth_provider=AuthProvider.LOCAL,
        avatar_seed=email,
        avatar_style="pixel",
        deleted_at=deleted_at,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _build_app() -> FastAPI:
    app = FastAPI()
    app.include_router(admin_router, prefix="/api")
    return app


def _override_deps(
    app: FastAPI,
    session,
    current_user: User,
    *,
    super_admin: bool = False,
):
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
    if super_admin:
        app.dependency_overrides[require_super_admin] = lambda: current_user
    else:

        async def _deny_super():
            from fastapi import HTTPException

            raise HTTPException(status_code=403, detail="Super admin required")

        app.dependency_overrides[require_super_admin] = _deny_super


def _mock_result(*, scalar: object = None, scalars_all: list | None = None, first=None):
    """Build a MagicMock approximating a SQLAlchemy Result."""
    m = MagicMock()
    m.scalar_one.return_value = scalar
    m.scalar_one_or_none.return_value = scalar
    scalars = MagicMock()
    scalars.all.return_value = scalars_all or []
    scalars.first.return_value = first
    m.scalars.return_value = scalars
    return m


def _audit_rows(session) -> list[AuditLog]:
    return [c.args[0] for c in session.add.call_args_list if isinstance(c.args[0], AuditLog)]


# ---------------------------------------------------------------------------
# GET /api/admin/users
# ---------------------------------------------------------------------------
class TestListUsers:
    @pytest.mark.asyncio
    async def test_returns_items_and_pagination(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        u1 = _make_user(email="a@x.com")
        u2 = _make_user(email="b@x.com")
        session = AsyncMock()
        session.execute.side_effect = [
            _mock_result(scalar=2),
            _mock_result(scalars_all=[u1, u2]),
        ]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.get("/api/admin/users")

        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2
        assert data["page"] == 1
        assert data["has_more"] is False

    @pytest.mark.asyncio
    async def test_non_admin_forbidden(self):
        from swarm.api.auth.dependencies import require_admin

        app = _build_app()
        session = AsyncMock()

        async def _deny():
            from fastapi import HTTPException

            raise HTTPException(status_code=403, detail="Admin required")

        async def _fake_get_session():
            yield session

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = _fake_get_session
        app.dependency_overrides[require_admin] = _deny

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.get("/api/admin/users")

        assert resp.status_code == 403


# ---------------------------------------------------------------------------
# PATCH /api/admin/users/{id}
# ---------------------------------------------------------------------------
class TestPatchUser:
    @pytest.mark.asyncio
    async def test_admin_cannot_change_role(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        target = _make_user(email="target@x.com")
        session = AsyncMock()
        session.execute.side_effect = [_mock_result(first=target)]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.patch(f"/api/admin/users/{target.id}", json={"role": "admin"})

        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_super_admin_changes_role_writes_audit(self):
        boss = _make_user(role=UserRole.SUPER_ADMIN, email="boss@x.com")
        target = _make_user(role=UserRole.USER, email="u@x.com")

        async def _fake_refresh(obj):
            return None

        session = AsyncMock()
        session.refresh = _fake_refresh
        session.add = MagicMock()
        session.execute.side_effect = [_mock_result(first=target)]

        app = _build_app()
        _override_deps(app, session, boss, super_admin=True)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.patch(f"/api/admin/users/{target.id}", json={"role": "admin"})

        assert resp.status_code == 200
        assert target.role == UserRole.ADMIN
        rows = _audit_rows(session)
        assert len(rows) == 1
        assert rows[0].action == "user.role_change"
        assert rows[0].entity_type == "user"
        assert rows[0].actor_id == boss.id
        assert rows[0].audit_metadata["from"] == "user"
        assert rows[0].audit_metadata["to"] == "admin"

    @pytest.mark.asyncio
    async def test_cannot_self_demote(self):
        boss = _make_user(role=UserRole.SUPER_ADMIN, email="boss@x.com")
        session = AsyncMock()
        session.execute.side_effect = [_mock_result(first=boss)]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, boss, super_admin=True)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.patch(f"/api/admin/users/{boss.id}", json={"role": "admin"})

        assert resp.status_code == 400
        assert "demote yourself" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_cannot_demote_last_super_admin(self):
        boss = _make_user(role=UserRole.SUPER_ADMIN, email="boss@x.com")
        target = _make_user(role=UserRole.SUPER_ADMIN, email="only@x.com")
        session = AsyncMock()
        session.execute.side_effect = [
            _mock_result(first=target),  # load target
            _mock_result(scalar=1),  # count super admins
        ]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, boss, super_admin=True)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.patch(f"/api/admin/users/{target.id}", json={"role": "admin"})

        assert resp.status_code == 400
        assert "last super admin" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_cannot_self_deactivate(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        session = AsyncMock()
        session.execute.side_effect = [_mock_result(first=admin)]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.patch(f"/api/admin/users/{admin.id}", json={"is_active": False})

        assert resp.status_code == 400
        assert "deactivate yourself" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_deactivate_writes_audit(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        target = _make_user(email="u@x.com", is_active=True)

        async def _fake_refresh(obj):
            return None

        session = AsyncMock()
        session.refresh = _fake_refresh
        session.add = MagicMock()
        session.execute.side_effect = [_mock_result(first=target)]

        app = _build_app()
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.patch(f"/api/admin/users/{target.id}", json={"is_active": False})

        assert resp.status_code == 200
        assert target.is_active is False
        rows = _audit_rows(session)
        assert len(rows) == 1
        assert rows[0].action == "user.deactivate"


# ---------------------------------------------------------------------------
# DELETE /api/admin/users/{id}
# ---------------------------------------------------------------------------
class TestSoftDelete:
    @pytest.mark.asyncio
    async def test_cannot_delete_self(self):
        boss = _make_user(role=UserRole.SUPER_ADMIN, email="boss@x.com")
        session = AsyncMock()
        session.execute.side_effect = [_mock_result(first=boss)]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, boss, super_admin=True)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.delete(f"/api/admin/users/{boss.id}")

        assert resp.status_code == 400
        assert "delete yourself" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_cannot_delete_last_super_admin(self):
        boss = _make_user(role=UserRole.SUPER_ADMIN, email="boss@x.com")
        target = _make_user(role=UserRole.SUPER_ADMIN, email="only@x.com")
        session = AsyncMock()
        session.execute.side_effect = [
            _mock_result(first=target),
            _mock_result(scalar=1),
        ]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, boss, super_admin=True)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.delete(f"/api/admin/users/{target.id}")

        assert resp.status_code == 400
        assert "last super admin" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_soft_delete_sets_deleted_at_and_audit(self):
        boss = _make_user(role=UserRole.SUPER_ADMIN, email="boss@x.com")
        target = _make_user(role=UserRole.USER, email="u@x.com")
        session = AsyncMock()
        session.execute.side_effect = [_mock_result(first=target)]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, boss, super_admin=True)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.delete(f"/api/admin/users/{target.id}")

        assert resp.status_code == 200
        assert target.deleted_at is not None
        assert target.is_active is False
        rows = _audit_rows(session)
        assert len(rows) == 1
        assert rows[0].action == "user.soft_delete"
        assert rows[0].entity_id == target.id


# ---------------------------------------------------------------------------
# POST /api/admin/users/{id}/resend-verification
# ---------------------------------------------------------------------------
class TestResendVerification:
    @pytest.mark.asyncio
    async def test_already_verified_returns_409(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        target = _make_user(email="u@x.com", email_verified=True)
        session = AsyncMock()
        session.execute.side_effect = [_mock_result(first=target)]
        session.add = MagicMock()

        app = _build_app()
        app.state.email_service = MagicMock()
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.post(f"/api/admin/users/{target.id}/resend-verification")

        assert resp.status_code == 409

    @pytest.mark.asyncio
    async def test_success_sends_email_and_writes_audit(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        target = _make_user(email="u@x.com", email_verified=False)
        session = AsyncMock()
        session.execute.side_effect = [_mock_result(first=target)]
        session.add = MagicMock()

        app = _build_app()
        email_service = MagicMock()
        email_service.send_verification_email = AsyncMock(return_value=None)
        app.state.email_service = email_service
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.post(f"/api/admin/users/{target.id}/resend-verification")

        assert resp.status_code == 200
        email_service.send_verification_email.assert_awaited_once()
        rows = _audit_rows(session)
        assert len(rows) == 1
        assert rows[0].action == "user.resend_verification"


# ---------------------------------------------------------------------------
# GET /api/admin/users with include_deleted / deleted_only
# ---------------------------------------------------------------------------
class TestListUsersDeletedFilters:
    @pytest.mark.asyncio
    async def test_default_omits_deleted(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        active = _make_user(email="a@x.com")
        session = AsyncMock()
        session.execute.side_effect = [
            _mock_result(scalar=1),
            _mock_result(scalars_all=[active]),
        ]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.get("/api/admin/users")

        assert resp.status_code == 200
        # Sanity: route accepted with no extra params and surfaced the row.
        assert resp.json()["total"] == 1

    @pytest.mark.asyncio
    async def test_deleted_only_returns_deleted_rows(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        gone = _make_user(email="gone@x.com", deleted_at=_NOW, is_active=False)
        session = AsyncMock()
        session.execute.side_effect = [
            _mock_result(scalar=1),
            _mock_result(scalars_all=[gone]),
        ]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.get("/api/admin/users?deleted_only=true")

        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1
        assert body["items"][0]["deleted_at"] is not None

    @pytest.mark.asyncio
    async def test_include_deleted_does_not_force_filter(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        active = _make_user(email="a@x.com")
        gone = _make_user(email="g@x.com", deleted_at=_NOW, is_active=False)
        session = AsyncMock()
        session.execute.side_effect = [
            _mock_result(scalar=2),
            _mock_result(scalars_all=[active, gone]),
        ]
        session.add = MagicMock()

        app = _build_app()
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.get("/api/admin/users?include_deleted=true")

        assert resp.status_code == 200
        assert resp.json()["total"] == 2


# ---------------------------------------------------------------------------
# POST /api/admin/users/{id}/restore
# ---------------------------------------------------------------------------
class TestRestoreUser:
    @pytest.mark.asyncio
    async def test_admin_forbidden(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@x.com")
        session = AsyncMock()

        app = _build_app()
        # super_admin=False so require_super_admin denies.
        _override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.post(f"/api/admin/users/{uuid.uuid4()}/restore")

        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_restore_clears_deleted_and_writes_audit(self):
        boss = _make_user(role=UserRole.SUPER_ADMIN, email="boss@x.com")
        target = _make_user(email="gone@x.com", is_active=False, deleted_at=_NOW)

        async def _fake_refresh(obj):
            return None

        session = AsyncMock()
        session.refresh = _fake_refresh
        session.add = MagicMock()
        session.execute.side_effect = [_mock_result(first=target)]

        app = _build_app()
        _override_deps(app, session, boss, super_admin=True)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.post(f"/api/admin/users/{target.id}/restore")

        assert resp.status_code == 200
        assert target.deleted_at is None
        assert target.is_active is True
        rows = _audit_rows(session)
        assert len(rows) == 1
        assert rows[0].action == "user.restore"
        assert rows[0].entity_id == target.id

    @pytest.mark.asyncio
    async def test_restore_idempotent_on_active_user(self):
        boss = _make_user(role=UserRole.SUPER_ADMIN, email="boss@x.com")
        target = _make_user(email="ok@x.com", is_active=True, deleted_at=None)
        session = AsyncMock()
        session.refresh = AsyncMock()
        session.add = MagicMock()
        session.execute.side_effect = [_mock_result(first=target)]

        app = _build_app()
        _override_deps(app, session, boss, super_admin=True)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as ac:
            resp = await ac.post(f"/api/admin/users/{target.id}/restore")

        assert resp.status_code == 200
        # No audit row written for a no-op restore.
        assert _audit_rows(session) == []

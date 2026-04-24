"""Tests that all protected routes enforce JWT auth and role requirements.

Each test class covers one route file. For every protected endpoint we verify:
- 401 when no token is provided
- 403 when the caller lacks the required role (for admin-only routes)
- 2xx when a valid token with the correct role is provided

Webhook routes (Chatwoot, Telegram) and the LinkedIn OAuth callback are
intentionally left unprotected and are NOT tested here.
"""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.auth.security import create_access_token, hash_password
from swarm.database.models.user import User, UserRole

TEST_SECRET = "a" * 32
_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Shared helpers (mirrors test_auth_routes.py pattern)
# ---------------------------------------------------------------------------


def _make_user(role: UserRole = UserRole.USER, is_active: bool = True) -> User:
    return User(
        id=uuid.uuid4(),
        email="test@example.com",
        password_hash=hash_password("testpassword"),
        display_name=None,
        role=role,
        is_active=is_active,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_token(user: User) -> str:
    return create_access_token(str(user.id), user.role.value)


def _mock_session_with_user(user: User | None) -> AsyncMock:
    """Return a mock AsyncSession where the first execute() returns *user*
    (consumed by get_current_user) and all subsequent calls return None/empty
    (so handler queries hit 404 or return empty lists instead of crashing
    on type mismatches)."""
    auth_result = MagicMock()
    auth_result.scalars.return_value.first.return_value = user

    empty_result = MagicMock()
    empty_result.scalars.return_value.first.return_value = None
    empty_result.scalars.return_value.all.return_value = []

    session = AsyncMock()
    session.execute = AsyncMock(side_effect=[auth_result] + [empty_result] * 10)
    session.add = MagicMock()

    async def _fake_refresh(obj):
        if getattr(obj, "created_at", None) is None:
            obj.created_at = _NOW
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = _NOW

    session.refresh = _fake_refresh
    return session


def _build_app(router) -> FastAPI:
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return app


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------


class TestEventsAuth:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _app(self, user: User | None) -> FastAPI:
        from swarm.api.routes.events import router
        from swarm.database.session import get_session

        session = _mock_session_with_user(user)
        app = _build_app(router)
        app.dependency_overrides[get_session] = lambda: session
        return app

    # -- POST /api/events (require_admin) --

    @pytest.mark.asyncio
    async def test_create_event_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post("/api/events", json={"title": "t", "type": "conference"})
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_create_event_user_forbidden(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/events",
                json={"title": "t", "type": "conference"},
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 403

    @pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.SUPER_ADMIN])
    @pytest.mark.asyncio
    async def test_create_event_admin_allowed(self, role):
        user = _make_user(role=role)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/events",
                json={"title": "t", "type": "conference", "description": "d", "source_url": "https://x.com"},
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code not in (401, 403)

    @pytest.mark.asyncio
    async def test_get_events_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/events")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_get_events_user_allowed(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/events", headers=_auth_header(_make_token(user)))
        assert r.status_code == 200

    # -- GET /api/events/{id} (get_current_user) --

    @pytest.mark.asyncio
    async def test_get_event_by_id_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/events/{uuid.uuid4()}")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_get_event_by_id_user_allowed(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/events/{uuid.uuid4()}", headers=_auth_header(_make_token(user)))
        assert r.status_code not in (401, 403)

    # -- PATCH /api/events/{id} (require_admin) --

    @pytest.mark.asyncio
    async def test_update_event_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(f"/api/events/{uuid.uuid4()}", json={"status": "active"})
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_update_event_user_forbidden(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/events/{uuid.uuid4()}",
                json={"status": "active"},
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 403

    @pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.SUPER_ADMIN])
    @pytest.mark.asyncio
    async def test_update_event_admin_allowed(self, role):
        user = _make_user(role=role)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/events/{uuid.uuid4()}",
                json={"status": "active"},
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code not in (401, 403)

    # -- DELETE /api/events/{id} (require_admin) --

    @pytest.mark.asyncio
    async def test_delete_event_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.delete(f"/api/events/{uuid.uuid4()}")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_delete_event_user_forbidden(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.delete(
                f"/api/events/{uuid.uuid4()}",
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 403

    @pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.SUPER_ADMIN])
    @pytest.mark.asyncio
    async def test_delete_event_admin_allowed(self, role):
        user = _make_user(role=role)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.delete(
                f"/api/events/{uuid.uuid4()}",
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code not in (401, 403)


# ---------------------------------------------------------------------------
# Drafts
# ---------------------------------------------------------------------------


class TestDraftsAuth:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _app(self, user: User | None) -> FastAPI:
        from swarm.api.routes.drafts import router
        from swarm.database.session import get_session

        session = _mock_session_with_user(user)
        app = _build_app(router)
        app.dependency_overrides[get_session] = lambda: session
        return app

    # -- GET /api/content/drafts (get_current_user) --

    @pytest.mark.asyncio
    async def test_get_drafts_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/content/drafts")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_get_drafts_user_allowed(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/content/drafts", headers=_auth_header(_make_token(user)))
        assert r.status_code == 200

    # -- GET /api/content/drafts/event/{event_id} (get_current_user) --

    @pytest.mark.asyncio
    async def test_get_draft_by_event_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(f"/api/content/drafts/event/{uuid.uuid4()}")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_get_draft_by_event_user_allowed(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(
                f"/api/content/drafts/event/{uuid.uuid4()}",
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 200

    # -- PATCH /api/content/drafts/{id}/approve (require_admin) --

    @pytest.mark.asyncio
    async def test_approve_draft_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(f"/api/content/drafts/{uuid.uuid4()}/approve")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_approve_draft_user_forbidden(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/content/drafts/{uuid.uuid4()}/approve",
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 403

    @pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.SUPER_ADMIN])
    @pytest.mark.asyncio
    async def test_approve_draft_admin_allowed(self, role):
        user = _make_user(role=role)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/content/drafts/{uuid.uuid4()}/approve",
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code not in (401, 403)

    # -- PATCH /api/content/drafts/{id}/reject (require_admin) --

    @pytest.mark.asyncio
    async def test_reject_draft_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/content/drafts/{uuid.uuid4()}/reject",
                json={"rejection_reason": "bad"},
            )
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_reject_draft_user_forbidden(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/content/drafts/{uuid.uuid4()}/reject",
                json={"rejection_reason": "bad"},
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 403

    @pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.SUPER_ADMIN])
    @pytest.mark.asyncio
    async def test_reject_draft_admin_allowed(self, role):
        user = _make_user(role=role)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.patch(
                f"/api/content/drafts/{uuid.uuid4()}/reject",
                json={"rejection_reason": "bad"},
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code not in (401, 403)


# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------


class TestContentAuth:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _app(self, user: User | None) -> FastAPI:
        from swarm.api.routes.content import router
        from swarm.database.session import get_session

        session = _mock_session_with_user(user)
        app = _build_app(router)
        app.dependency_overrides[get_session] = lambda: session
        return app

    # -- POST /api/content/generate (require_admin) --

    @pytest.mark.asyncio
    async def test_generate_content_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/content/generate",
                json={"event_id": str(uuid.uuid4()), "platform": "linkedin"},
            )
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_generate_content_user_forbidden(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/content/generate",
                json={"event_id": str(uuid.uuid4()), "platform": "linkedin"},
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 403

    @pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.SUPER_ADMIN])
    @pytest.mark.asyncio
    async def test_generate_content_admin_allowed(self, role):
        user = _make_user(role=role)
        app = self._app(user)
        # The handler accesses request.app.state.redis_pool, so we mock it
        app.state.redis_pool = MagicMock()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            with patch("swarm.api.routes.content.ContentGenerationService") as mock_svc_cls:
                mock_svc = AsyncMock()
                mock_svc.generate.return_value = "job-123"
                mock_svc_cls.return_value = mock_svc
                r = await ac.post(
                    "/api/content/generate",
                    json={"event_id": str(uuid.uuid4()), "platform": "linkedin"},
                    headers=_auth_header(_make_token(user)),
                )
        assert r.status_code == 202


# ---------------------------------------------------------------------------
# Publish
# ---------------------------------------------------------------------------


class TestPublishAuth:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _app(self, user: User | None) -> FastAPI:
        from swarm.api.routes.publish import router
        from swarm.database.session import get_session

        session = _mock_session_with_user(user)
        app = _build_app(router)
        app.dependency_overrides[get_session] = lambda: session
        return app

    # -- POST /api/publish/linkedin (require_admin) --

    @pytest.mark.asyncio
    async def test_publish_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/publish/linkedin",
                json={"draft_id": str(uuid.uuid4())},
            )
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_publish_user_forbidden(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.post(
                "/api/publish/linkedin",
                json={"draft_id": str(uuid.uuid4())},
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 403

    @pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.SUPER_ADMIN])
    @pytest.mark.asyncio
    async def test_publish_admin_allowed(self, role):
        user = _make_user(role=role)
        app = self._app(user)
        app.state.redis_pool = MagicMock()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            with patch("swarm.api.routes.publish.LinkedinPublishService") as mock_svc_cls:
                mock_svc = AsyncMock()
                mock_svc.publish.return_value = "job-456"
                mock_svc_cls.return_value = mock_svc
                r = await ac.post(
                    "/api/publish/linkedin",
                    json={"draft_id": str(uuid.uuid4())},
                    headers=_auth_header(_make_token(user)),
                )
        assert r.status_code == 202


# ---------------------------------------------------------------------------
# LinkedIn
# ---------------------------------------------------------------------------


class TestLinkedInAuth:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _app(self, user: User | None) -> FastAPI:
        from swarm.api.routes.linkedin import router
        from swarm.database.session import get_session

        session = _mock_session_with_user(user)
        app = _build_app(router)
        app.dependency_overrides[get_session] = lambda: session
        return app

    # -- GET /api/linkedin/auth (require_admin) --

    @pytest.mark.asyncio
    async def test_linkedin_auth_no_token(self):
        app = self._app(None)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get("/api/linkedin/auth")
        assert r.status_code == 401

    @pytest.mark.asyncio
    async def test_linkedin_auth_user_forbidden(self):
        user = _make_user(role=UserRole.USER)
        app = self._app(user)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(
                "/api/linkedin/auth",
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 403

    @pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.SUPER_ADMIN])
    @pytest.mark.asyncio
    async def test_linkedin_auth_admin_allowed(self, role):
        user = _make_user(role=role)
        app = self._app(user)
        mock_redis = AsyncMock()
        app.state.redis_store = mock_redis
        mock_client = MagicMock()
        mock_client.get_auth_url.return_value = "https://linkedin.com/oauth"
        app.state.linkedin_client = mock_client
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            r = await ac.get(
                "/api/linkedin/auth",
                headers=_auth_header(_make_token(user)),
            )
        assert r.status_code == 200

    # -- GET /api/linkedin/callback (no auth -- OAuth redirect) --

    @pytest.mark.asyncio
    async def test_linkedin_callback_remains_public(self):
        """LinkedIn callback must stay public -- LinkedIn redirects to it."""
        app = self._app(None)
        mock_redis = AsyncMock()
        mock_redis.get_auth_state.return_value = "1"
        app.state.redis_store = mock_redis
        mock_client = AsyncMock()
        mock_client.exchange_code_for_token.return_value = {
            "access_token": "tok",
            "id_token": "eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ1aWQiLCJuYW1lIjoiVGVzdCJ9.sig",
            "expires_in": 3600,
        }
        app.state.linkedin_client = mock_client
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            with patch("swarm.api.routes.linkedin.jwt.decode") as mock_decode:
                mock_decode.return_value = {"sub": "uid", "name": "Test"}
                r = await ac.get("/api/linkedin/callback?code=abc&state=xyz")
        # Should not be 401/403 -- auth is not required
        assert r.status_code != 401
        assert r.status_code != 403

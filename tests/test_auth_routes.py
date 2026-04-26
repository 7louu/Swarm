import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.auth.security import create_access_token, hash_password
from swarm.api.routes.auth import router
from swarm.database.models.user import User, UserRole

TEST_SECRET = "a" * 32
_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user(
    role=UserRole.USER,
    is_active=True,
    email="test@example.com",
    password="securepassword",
) -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        password_hash=hash_password(password),
        display_name=None,
        role=role,
        is_active=is_active,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_token(user: User) -> str:
    return create_access_token(str(user.id), user.role.value)


def _build_app() -> FastAPI:
    app = FastAPI()
    app.include_router(router, prefix="/api")
    return app


def _mock_session_with_user(user: User | None) -> AsyncMock:
    mock_result = MagicMock()
    mock_result.scalars.return_value.first.return_value = user
    session = AsyncMock()
    session.execute.return_value = mock_result
    session.add = MagicMock()

    async def _fake_refresh(obj):
        if obj.created_at is None:
            obj.created_at = _NOW
        if obj.updated_at is None:
            obj.updated_at = _NOW

    session.refresh = _fake_refresh
    return session


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
class TestLogin:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_login_success(self):
        user = _make_user(password="correctpassword")
        session = _mock_session_with_user(user)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/login",
                json={"email": "test@example.com", "password": "correctpassword"},
            )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_login_wrong_password(self):
        user = _make_user(password="correctpassword")
        session = _mock_session_with_user(user)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/login",
                json={"email": "test@example.com", "password": "wrongpassword"},
            )

        assert response.status_code == 401
        assert "invalid credentials" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_login_nonexistent_user(self):
        session = _mock_session_with_user(None)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/login",
                json={"email": "ghost@example.com", "password": "somepassword"},
            )

        assert response.status_code == 401
        assert "invalid credentials" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_login_deactivated_user(self):
        user = _make_user(password="correctpassword", is_active=False)
        session = _mock_session_with_user(user)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/login",
                json={"email": "test@example.com", "password": "correctpassword"},
            )

        assert response.status_code == 403
        assert "deactivated" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_login_invalid_email_format(self):
        app = _build_app()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/login",
                json={"email": "not-an-email", "password": "somepassword"},
            )

        assert response.status_code == 422


# ---------------------------------------------------------------------------
# Login Rate Limiting
# ---------------------------------------------------------------------------
class TestLoginRateLimit:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _build_app_with_redis(self):
        app = _build_app()
        redis_mock = AsyncMock()
        redis_mock.incr = AsyncMock(side_effect=lambda _key: self._counter())
        redis_mock.expire = AsyncMock()
        redis_mock.ttl = AsyncMock(return_value=45)

        store_mock = MagicMock()
        store_mock._conn = redis_mock
        store_mock._key = lambda *parts: ":".join(("swarm", *parts))
        app.state.redis_store = store_mock
        return app

    def _counter(self):
        self._count = getattr(self, "_count", 0) + 1
        return self._count

    @pytest.mark.asyncio
    async def test_under_limit_passes(self):
        user = _make_user(password="correctpassword")
        session = _mock_session_with_user(user)

        app = self._build_app_with_redis()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            for _ in range(5):
                response = await ac.post(
                    "/api/auth/login",
                    json={"email": "test@example.com", "password": "correctpassword"},
                )
                assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_over_limit_returns_429(self):
        user = _make_user(password="correctpassword")
        session = _mock_session_with_user(user)

        app = self._build_app_with_redis()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            for _ in range(5):
                await ac.post(
                    "/api/auth/login",
                    json={"email": "test@example.com", "password": "correctpassword"},
                )

            response = await ac.post(
                "/api/auth/login",
                json={"email": "test@example.com", "password": "correctpassword"},
            )

        assert response.status_code == 429
        assert "retry-after" in response.headers
        assert "too many" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_no_redis_store_skips_limiting(self):
        user = _make_user(password="correctpassword")
        session = _mock_session_with_user(user)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            for _ in range(10):
                response = await ac.post(
                    "/api/auth/login",
                    json={"email": "test@example.com", "password": "correctpassword"},
                )
                assert response.status_code == 200


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------
class TestRegister:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _override_deps(self, app: FastAPI, session: AsyncMock, current_user: User):
        from swarm.api.auth.dependencies import get_current_user, require_admin
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session
        app.dependency_overrides[require_admin] = lambda: current_user
        app.dependency_overrides[get_current_user] = lambda: current_user

    @pytest.mark.asyncio
    async def test_super_admin_creates_admin(self):
        super_admin = _make_user(role=UserRole.SUPER_ADMIN, email="boss@example.com")
        # Session: first call = duplicate check (None), second call not needed for register
        session = _mock_session_with_user(None)

        app = _build_app()
        self._override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/register",
                json={"email": "newadmin@example.com", "password": "adminpass123", "role": "admin"},
            )

        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newadmin@example.com"
        assert data["role"] == "admin"
        session.add.assert_called_once()
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_super_admin_creates_user(self):
        super_admin = _make_user(role=UserRole.SUPER_ADMIN, email="boss@example.com")
        session = _mock_session_with_user(None)

        app = _build_app()
        self._override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/register",
                json={"email": "newuser@example.com", "password": "userpass123"},
            )

        assert response.status_code == 201
        assert response.json()["role"] == "user"

    @pytest.mark.asyncio
    async def test_admin_creates_user(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@example.com")
        session = _mock_session_with_user(None)

        app = _build_app()
        self._override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/register",
                json={"email": "newuser@example.com", "password": "userpass123", "role": "user"},
            )

        assert response.status_code == 201
        assert response.json()["role"] == "user"

    @pytest.mark.asyncio
    async def test_admin_cannot_create_admin(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@example.com")
        session = _mock_session_with_user(None)

        app = _build_app()
        self._override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/register",
                json={"email": "newadmin@example.com", "password": "adminpass123", "role": "admin"},
            )

        assert response.status_code == 403
        assert "super admin" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_admin_cannot_create_super_admin(self):
        admin = _make_user(role=UserRole.ADMIN, email="admin@example.com")
        session = _mock_session_with_user(None)

        app = _build_app()
        self._override_deps(app, session, admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/register",
                json={"email": "hack@example.com", "password": "hackpass123", "role": "super_admin"},
            )

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_duplicate_email_returns_409(self):
        super_admin = _make_user(role=UserRole.SUPER_ADMIN, email="boss@example.com")
        existing_user = _make_user(email="taken@example.com")
        session = _mock_session_with_user(existing_user)

        app = _build_app()
        self._override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/register",
                json={"email": "taken@example.com", "password": "password123"},
            )

        assert response.status_code == 409
        assert "already exists" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_short_password_returns_422(self):
        super_admin = _make_user(role=UserRole.SUPER_ADMIN, email="boss@example.com")
        session = _mock_session_with_user(None)

        app = _build_app()
        self._override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/register",
                json={"email": "new@example.com", "password": "short"},
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_without_auth_returns_401(self):
        app = _build_app()
        # No dependency overrides -> require_admin will demand a real token
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/register",
                json={"email": "new@example.com", "password": "password123"},
            )

        assert response.status_code == 401


# ---------------------------------------------------------------------------
# Get Me
# ---------------------------------------------------------------------------
class TestGetMe:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_get_me_returns_profile(self):
        from swarm.api.auth.dependencies import get_current_user

        user = _make_user(email="me@example.com", role=UserRole.ADMIN)

        app = _build_app()
        app.dependency_overrides[get_current_user] = lambda: user

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/auth/me")

        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "me@example.com"
        assert data["role"] == "admin"
        assert "password_hash" not in data

    @pytest.mark.asyncio
    async def test_get_me_without_auth_returns_401(self):
        app = _build_app()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/auth/me")

        assert response.status_code == 401


# ---------------------------------------------------------------------------
# Update Me
# ---------------------------------------------------------------------------
class TestUpdateMe:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _override_deps(self, app: FastAPI, session: AsyncMock, current_user: User):
        from swarm.api.auth.dependencies import get_current_user
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session
        app.dependency_overrides[get_current_user] = lambda: current_user

    @pytest.mark.asyncio
    async def test_update_display_name(self):
        user = _make_user(email="me@example.com")
        session = AsyncMock()
        session.add = MagicMock()
        session.refresh = AsyncMock(side_effect=lambda u: None)

        app = _build_app()
        self._override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch(
                "/api/auth/me",
                json={"display_name": "New Name"},
            )

        assert response.status_code == 200
        assert user.display_name == "New Name"
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_update_password(self):
        user = _make_user(email="me@example.com", password="oldpassword1")
        old_hash = user.password_hash
        session = AsyncMock()
        session.add = MagicMock()
        session.refresh = AsyncMock(side_effect=lambda u: None)

        app = _build_app()
        self._override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch(
                "/api/auth/me",
                json={"password": "newpassword1"},
            )

        assert response.status_code == 200
        assert user.password_hash != old_hash

    @pytest.mark.asyncio
    async def test_update_short_password_returns_422(self):
        user = _make_user(email="me@example.com")
        session = AsyncMock()

        app = _build_app()
        self._override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch(
                "/api/auth/me",
                json={"password": "short"},
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_update_empty_body_returns_422(self):
        user = _make_user(email="me@example.com")
        session = AsyncMock()

        app = _build_app()
        self._override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch("/api/auth/me", json={})

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_update_me_without_auth_returns_401(self):
        app = _build_app()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch("/api/auth/me", json={"display_name": "Hacker"})

        assert response.status_code == 401


# ---------------------------------------------------------------------------
# CLI create-super-admin
# ---------------------------------------------------------------------------
class TestCreateSuperAdminCLI:
    @pytest.mark.asyncio
    async def test_create_super_admin_success(self):
        from swarm.cli.db import _create_super_admin

        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        session = AsyncMock()
        session.add = MagicMock()
        session.execute.return_value = mock_result

        async def fake_get_session():
            yield session

        with patch("swarm.database.session.get_session", fake_get_session):
            await _create_super_admin("admin@example.com", "securepass1")

        session.add.assert_called_once()
        added_user = session.add.call_args[0][0]
        assert added_user.email == "admin@example.com"
        assert added_user.role == UserRole.SUPER_ADMIN
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_create_super_admin_duplicate_exits(self):
        import click

        from swarm.cli.db import _create_super_admin

        existing = _make_user(email="admin@example.com")
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = existing
        session = AsyncMock()
        session.execute.return_value = mock_result

        async def fake_get_session():
            yield session

        with patch("swarm.database.session.get_session", fake_get_session):
            with pytest.raises(click.exceptions.Exit):
                await _create_super_admin("admin@example.com", "securepass1")

        session.add.assert_not_called()


# ---------------------------------------------------------------------------
# Cookie-based auth (L1)
# ---------------------------------------------------------------------------
class TestCookieAuth:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        monkeypatch.setenv("SWARM_AUTH_COOKIE_SECURE", "false")
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_login_sets_session_cookie(self):
        user = _make_user(password="correctpassword")
        session = _mock_session_with_user(user)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/login",
                json={"email": "test@example.com", "password": "correctpassword"},
            )

        assert response.status_code == 200
        set_cookie = response.headers.get("set-cookie", "")
        assert "swarm_session=" in set_cookie
        assert "HttpOnly" in set_cookie
        assert "SameSite=lax" in set_cookie.lower() or "samesite=lax" in set_cookie.lower()

    @pytest.mark.asyncio
    async def test_cookie_authenticates_get_me(self):
        user = _make_user()
        session = _mock_session_with_user(user)
        token = _make_token(user)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(
                "/api/auth/me",
                cookies={"swarm_session": token},
            )

        assert response.status_code == 200
        assert response.json()["email"] == user.email

    @pytest.mark.asyncio
    async def test_bearer_still_authenticates_when_cookie_missing(self):
        user = _make_user()
        session = _mock_session_with_user(user)
        token = _make_token(user)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(
                "/api/auth/me",
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_logout_clears_cookie(self):
        user = _make_user()
        session = _mock_session_with_user(user)
        token = _make_token(user)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/logout",
                cookies={"swarm_session": token},
            )

        assert response.status_code == 204
        set_cookie = response.headers.get("set-cookie", "")
        # Delete sets Max-Age=0 or an expired date
        assert "swarm_session=" in set_cookie
        assert "Max-Age=0" in set_cookie or "max-age=0" in set_cookie or "1970" in set_cookie

    @pytest.mark.asyncio
    async def test_logout_without_auth_returns_401(self):
        app = _build_app()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post("/api/auth/logout")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_no_cookie_no_bearer_returns_401(self):
        app = _build_app()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/auth/me")

        assert response.status_code == 401


# ---------------------------------------------------------------------------
# Refresh-token rotation (M1)
# ---------------------------------------------------------------------------
class TestRefreshTokens:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        monkeypatch.setenv("SWARM_AUTH_COOKIE_SECURE", "false")
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_login_sets_refresh_cookie(self):
        user = _make_user(password="correctpassword")
        session = _mock_session_with_user(user)

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/login",
                json={"email": "test@example.com", "password": "correctpassword"},
            )

        assert response.status_code == 200
        cookies = response.headers.get_list("set-cookie")
        joined = "\n".join(cookies)
        assert "swarm_session=" in joined
        assert "swarm_refresh=" in joined
        assert "Path=/api/auth" in joined  # refresh cookie scoped

    @pytest.mark.asyncio
    async def test_refresh_without_cookie_returns_401(self):
        session = _mock_session_with_user(None)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post("/api/auth/refresh")

        assert response.status_code == 401
        assert "missing" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_refresh_with_invalid_cookie_returns_401(self):
        # session.execute returns no row -> find_refresh_token returns None.
        session = _mock_session_with_user(None)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/refresh",
                cookies={"swarm_refresh": "totally-bogus-token"},
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_refresh_rotates_and_returns_new_access_token(self):
        from datetime import timedelta as _td

        from swarm.api.auth.security import hash_refresh_token
        from swarm.database.models.refresh_token import RefreshToken

        user = _make_user()
        raw = "valid-refresh-token-cookie-value"
        token_row = RefreshToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=hash_refresh_token(raw),
            expires_at=_NOW + _td(days=7),
        )

        # First execute() call (find_refresh_token) returns the row;
        # second (load user) returns the user.
        result_token = MagicMock()
        result_token.scalars.return_value.first.return_value = token_row
        result_user = MagicMock()
        result_user.scalars.return_value.first.return_value = user

        session = AsyncMock()
        session.execute.side_effect = [result_token, result_user]
        session.add = MagicMock()

        async def _refresh(_obj):
            return None

        session.refresh = _refresh

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/refresh",
                cookies={"swarm_refresh": raw},
            )

        assert response.status_code == 200
        body = response.json()
        assert "access_token" in body
        # Old row was revoked
        assert token_row.revoked_at is not None
        # Both cookies re-issued
        joined = "\n".join(response.headers.get_list("set-cookie"))
        assert "swarm_session=" in joined
        assert "swarm_refresh=" in joined

    @pytest.mark.asyncio
    async def test_refresh_with_revoked_token_clears_cookies(self):
        from datetime import timedelta as _td

        from swarm.api.auth.security import hash_refresh_token
        from swarm.database.models.refresh_token import RefreshToken

        user = _make_user()
        raw = "already-revoked-token"
        token_row = RefreshToken(
            id=uuid.uuid4(),
            user_id=user.id,
            token_hash=hash_refresh_token(raw),
            expires_at=_NOW + _td(days=7),
            revoked_at=_NOW,
        )

        result_token = MagicMock()
        result_token.scalars.return_value.first.return_value = token_row
        # revoke_all_for_user runs an additional execute() that returns []
        result_active = MagicMock()
        result_active.scalars.return_value.all.return_value = []

        session = AsyncMock()
        session.execute.side_effect = [result_token, result_active]
        session.add = MagicMock()

        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/refresh",
                cookies={"swarm_refresh": raw},
            )

        assert response.status_code == 401
        assert "reuse" in response.json()["detail"].lower()
        joined = "\n".join(response.headers.get_list("set-cookie"))
        # Both cookies cleared
        assert "swarm_session=" in joined
        assert "swarm_refresh=" in joined
        assert "Max-Age=0" in joined or "max-age=0" in joined or "1970" in joined

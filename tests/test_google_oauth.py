import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.auth.google_oauth import (
    OAUTH_STATE_COOKIE,
    build_authorize_url,
    create_oauth_state_token,
    get_google_oauth_config,
)
from swarm.api.routes.auth import router
from swarm.database.models.user import AuthProvider, User, UserRole

_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user(email="existing@example.com", auth_provider=AuthProvider.LOCAL, is_active=True) -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        password_hash="hashed",
        display_name="Existing User",
        role=UserRole.USER,
        is_active=is_active,
        auth_provider=auth_provider,
        google_linked=False,
        email_verified=False,
        created_at=_NOW,
        updated_at=_NOW,
    )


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
        if getattr(obj, "created_at", None) is None:
            obj.created_at = _NOW
        if getattr(obj, "updated_at", None) is None:
            obj.updated_at = _NOW

    session.refresh = _fake_refresh
    return session


class _MockHttpxClient:
    """Context manager that returns canned token + userinfo responses."""

    def __init__(self, token_response: httpx.Response, userinfo_response: httpx.Response):
        self._token = token_response
        self._userinfo = userinfo_response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, data=None, **kwargs):
        return self._token

    async def get(self, url, headers=None, **kwargs):
        return self._userinfo


def _ok_json(payload: dict) -> httpx.Response:
    return httpx.Response(200, json=payload, request=httpx.Request("GET", "https://x"))


class TestGoogleLoginRedirect:
    @pytest.mark.asyncio
    async def test_login_redirects_to_google_and_sets_state_cookie(self):
        get_google_oauth_config.cache_clear()
        app = _build_app()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/auth/google/login", follow_redirects=False)

        assert response.status_code in (302, 307)
        assert response.headers["location"].startswith("https://accounts.google.com/o/oauth2/v2/auth")
        assert "client_id=test-client-id" in response.headers["location"]
        assert "state=" in response.headers["location"]
        set_cookie = response.headers.get("set-cookie", "")
        assert OAUTH_STATE_COOKIE in set_cookie
        assert "HttpOnly" in set_cookie


class TestGoogleCallback:
    @pytest.fixture(autouse=True)
    def _clear_cache(self):
        get_google_oauth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_callback_creates_new_user_and_sets_session_cookie(self, monkeypatch):
        session = _mock_session_with_user(None)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        state = create_oauth_state_token()

        token_resp = _ok_json({"access_token": "google-access", "token_type": "Bearer"})
        userinfo_resp = _ok_json(
            {
                "email": "new@example.com",
                "email_verified": True,
                "name": "New User",
                "sub": "google-sub-123",
            }
        )
        monkeypatch.setattr(
            "swarm.api.auth.google_oauth.httpx.AsyncClient",
            lambda *a, **kw: _MockHttpxClient(token_resp, userinfo_resp),
        )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(
                "/api/auth/google/callback",
                params={"code": "auth-code", "state": state},
                cookies={OAUTH_STATE_COOKIE: state},
                follow_redirects=False,
            )

        assert response.status_code in (302, 307)
        assert response.headers["location"] == "http://localhost:3000/welcome"
        set_cookie = response.headers.get("set-cookie", "")
        assert "swarm_session=" in set_cookie

        session.add.assert_called()
        # Login flow now also adds a RefreshToken row; pick out the User.
        added_users = [call.args[0] for call in session.add.call_args_list if isinstance(call.args[0], User)]
        assert len(added_users) == 1
        created = added_users[0]
        assert isinstance(created, User)
        assert created.email == "new@example.com"
        assert created.auth_provider == AuthProvider.GOOGLE
        assert created.google_linked is True
        assert created.email_verified is True
        assert created.password_hash is None

    @pytest.mark.asyncio
    async def test_callback_merges_existing_local_user_by_email(self, monkeypatch):
        existing = _make_user(email="merge@example.com", auth_provider=AuthProvider.LOCAL)
        session = _mock_session_with_user(existing)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        state = create_oauth_state_token()
        token_resp = _ok_json({"access_token": "google-access"})
        userinfo_resp = _ok_json({"email": "merge@example.com", "email_verified": True, "name": "Merged"})
        monkeypatch.setattr(
            "swarm.api.auth.google_oauth.httpx.AsyncClient",
            lambda *a, **kw: _MockHttpxClient(token_resp, userinfo_resp),
        )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(
                "/api/auth/google/callback",
                params={"code": "auth-code", "state": state},
                cookies={OAUTH_STATE_COOKIE: state},
                follow_redirects=False,
            )

        assert response.status_code in (302, 307)
        assert existing.google_linked is True
        assert existing.email_verified is True
        assert existing.auth_provider == AuthProvider.LOCAL

    @pytest.mark.asyncio
    async def test_callback_rejects_state_mismatch(self):
        session = _mock_session_with_user(None)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        good_state = create_oauth_state_token()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(
                "/api/auth/google/callback",
                params={"code": "auth-code", "state": good_state},
                cookies={OAUTH_STATE_COOKIE: "different-state"},
                follow_redirects=False,
            )

        assert response.status_code == 400
        assert "state" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_callback_rejects_missing_code(self):
        app = _build_app()
        state = create_oauth_state_token()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(
                "/api/auth/google/callback",
                params={"state": state},
                cookies={OAUTH_STATE_COOKIE: state},
                follow_redirects=False,
            )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_callback_rejects_google_error_param(self):
        app = _build_app()

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(
                "/api/auth/google/callback",
                params={"error": "access_denied"},
                follow_redirects=False,
            )

        assert response.status_code == 400
        assert "access_denied" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_callback_rejects_deactivated_user(self, monkeypatch):
        existing = _make_user(email="blocked@example.com", is_active=False)
        session = _mock_session_with_user(existing)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        state = create_oauth_state_token()
        token_resp = _ok_json({"access_token": "google-access"})
        userinfo_resp = _ok_json({"email": "blocked@example.com", "email_verified": True})
        monkeypatch.setattr(
            "swarm.api.auth.google_oauth.httpx.AsyncClient",
            lambda *a, **kw: _MockHttpxClient(token_resp, userinfo_resp),
        )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(
                "/api/auth/google/callback",
                params={"code": "auth-code", "state": state},
                cookies={OAUTH_STATE_COOKIE: state},
                follow_redirects=False,
            )

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_callback_rejects_unverified_google_email(self, monkeypatch):
        session = _mock_session_with_user(None)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        state = create_oauth_state_token()
        token_resp = _ok_json({"access_token": "google-access"})
        userinfo_resp = _ok_json({"email": "unverified@example.com", "email_verified": False, "name": "Nope"})
        monkeypatch.setattr(
            "swarm.api.auth.google_oauth.httpx.AsyncClient",
            lambda *a, **kw: _MockHttpxClient(token_resp, userinfo_resp),
        )

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(
                "/api/auth/google/callback",
                params={"code": "auth-code", "state": state},
                cookies={OAUTH_STATE_COOKIE: state},
                follow_redirects=False,
            )

        assert response.status_code == 403


class TestBuildAuthorizeUrl:
    def test_build_authorize_url_contains_required_params(self):
        get_google_oauth_config.cache_clear()
        url = build_authorize_url("some-state")
        assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
        assert "client_id=test-client-id" in url
        assert "state=some-state" in url
        assert "scope=openid+email+profile" in url
        assert "response_type=code" in url

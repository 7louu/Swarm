import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.routes.auth import router
from swarm.database.models.user import AuthProvider, User, UserRole

_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user(email="taken@example.com") -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        password_hash="hashed",
        display_name="Existing",
        role=UserRole.USER,
        is_active=True,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _build_app(email_service=None) -> FastAPI:
    app = FastAPI()
    app.include_router(router, prefix="/api")
    if email_service is not None:
        app.state.email_service = email_service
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


class TestPublicSignup:
    @pytest.mark.asyncio
    async def test_signup_creates_local_unverified_user_and_sends_email(self):
        session = _mock_session_with_user(None)
        email_service = MagicMock()
        email_service.send_verification_email = AsyncMock()
        app = _build_app(email_service=email_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/signup",
                json={
                    "email": "newbie@example.com",
                    "password": "longenough1",
                    "display_name": "New Bie",
                },
            )

        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "newbie@example.com"
        assert data["role"] == UserRole.USER.value
        assert data["auth_provider"] == AuthProvider.LOCAL.value
        assert data["email_verified"] is False
        assert data["google_linked"] is False
        assert data["onboarding_completed"] is False

        session.add.assert_called_once()
        created_user = session.add.call_args.args[0]
        assert isinstance(created_user, User)
        assert created_user.password_hash != "longenough1"
        assert created_user.password_hash.startswith("$2")

        email_service.send_verification_email.assert_awaited_once()
        call_args = email_service.send_verification_email.call_args
        assert call_args.args[0] == "newbie@example.com"
        assert "/verify/" in call_args.args[1]

    @pytest.mark.asyncio
    async def test_signup_lowercases_email(self):
        session = _mock_session_with_user(None)
        email_service = MagicMock()
        email_service.send_verification_email = AsyncMock()
        app = _build_app(email_service=email_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/signup",
                json={"email": "MiXeD@Example.COM", "password": "longenough1"},
            )

        assert response.status_code == 201
        assert response.json()["email"] == "mixed@example.com"

    @pytest.mark.asyncio
    async def test_signup_rejects_duplicate_email(self):
        existing = _make_user(email="taken@example.com")
        session = _mock_session_with_user(existing)
        email_service = MagicMock()
        email_service.send_verification_email = AsyncMock()
        app = _build_app(email_service=email_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/signup",
                json={"email": "taken@example.com", "password": "longenough1"},
            )

        assert response.status_code == 409
        session.add.assert_not_called()
        email_service.send_verification_email.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_signup_rejects_short_password(self):
        session = _mock_session_with_user(None)
        app = _build_app(email_service=MagicMock())
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/signup",
                json={"email": "new@example.com", "password": "short"},
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_signup_rejects_invalid_email(self):
        session = _mock_session_with_user(None)
        app = _build_app(email_service=MagicMock())
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/signup",
                json={"email": "not-an-email", "password": "longenough1"},
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_signup_ignores_role_and_other_fields_in_body(self):
        """SignupRequest does not accept a role field; attempts should not escalate."""
        session = _mock_session_with_user(None)
        email_service = MagicMock()
        email_service.send_verification_email = AsyncMock()
        app = _build_app(email_service=email_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/signup",
                json={
                    "email": "sneaky@example.com",
                    "password": "longenough1",
                    "role": "super_admin",
                    "email_verified": True,
                },
            )

        assert response.status_code == 201
        created_user = session.add.call_args.args[0]
        assert created_user.role == UserRole.USER
        assert created_user.email_verified is False

    @pytest.mark.asyncio
    async def test_signup_succeeds_even_if_email_send_fails(self):
        """Signup should not rollback if sending the verification email fails."""
        session = _mock_session_with_user(None)
        email_service = MagicMock()
        email_service.send_verification_email = AsyncMock(side_effect=RuntimeError("smtp down"))
        app = _build_app(email_service=email_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/signup",
                json={"email": "flaky@example.com", "password": "longenough1"},
            )

        assert response.status_code == 201
        session.add.assert_called_once()

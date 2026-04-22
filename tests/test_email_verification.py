import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import jwt
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.auth.config import get_auth_config
from swarm.api.auth.email_verification import (
    EMAIL_VERIFICATION_PURPOSE,
    create_email_verification_token,
    decode_email_verification_token,
)
from swarm.api.routes.auth import router
from swarm.database.models.user import User, UserRole

TEST_SECRET = "a" * 32
_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user(email="user@example.com", email_verified=False, is_active=True) -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        password_hash="hashed",
        display_name="Test User",
        role=UserRole.USER,
        is_active=is_active,
        email_verified=email_verified,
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


class TestEmailVerificationTokens:
    def test_token_roundtrip(self):
        user_id = uuid.uuid4()
        token = create_email_verification_token(user_id)
        assert decode_email_verification_token(token) == user_id

    def test_expired_token_raises_400(self):
        auth_config = get_auth_config()
        payload = {
            "sub": str(uuid.uuid4()),
            "purpose": EMAIL_VERIFICATION_PURPOSE,
            "iat": datetime.now(timezone.utc) - timedelta(hours=48),
            "exp": datetime.now(timezone.utc) - timedelta(hours=24),
        }
        token = jwt.encode(payload, auth_config.jwt_secret_key, algorithm=auth_config.jwt_algorithm)
        with pytest.raises(Exception) as exc_info:
            decode_email_verification_token(token)
        assert exc_info.value.status_code == 400
        assert "expired" in exc_info.value.detail.lower()

    def test_wrong_purpose_token_rejected(self):
        auth_config = get_auth_config()
        payload = {
            "sub": str(uuid.uuid4()),
            "purpose": "something_else",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        }
        token = jwt.encode(payload, auth_config.jwt_secret_key, algorithm=auth_config.jwt_algorithm)
        with pytest.raises(Exception) as exc_info:
            decode_email_verification_token(token)
        assert exc_info.value.status_code == 400

    def test_garbage_token_rejected(self):
        with pytest.raises(Exception) as exc_info:
            decode_email_verification_token("not-a-jwt")
        assert exc_info.value.status_code == 400


class TestVerifyEmailRoute:
    @pytest.mark.asyncio
    async def test_verify_marks_user_verified(self):
        user = _make_user(email_verified=False)
        session = _mock_session_with_user(user)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session
        token = create_email_verification_token(user.id)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(f"/api/auth/verify/{token}")

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "verified"
        assert body["already_verified"] is False
        assert user.email_verified is True
        session.add.assert_called_once_with(user)

    @pytest.mark.asyncio
    async def test_verify_idempotent_for_already_verified_user(self):
        user = _make_user(email_verified=True)
        session = _mock_session_with_user(user)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session
        token = create_email_verification_token(user.id)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(f"/api/auth/verify/{token}")

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "verified"
        assert body["already_verified"] is True
        session.add.assert_not_called()

    @pytest.mark.asyncio
    async def test_verify_rejects_invalid_token(self):
        session = _mock_session_with_user(None)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/auth/verify/not-a-jwt")

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_verify_rejects_token_for_missing_user(self):
        session = _mock_session_with_user(None)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session
        token = create_email_verification_token(uuid.uuid4())

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(f"/api/auth/verify/{token}")

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_verify_rejects_deactivated_user(self):
        user = _make_user(is_active=False)
        session = _mock_session_with_user(user)
        app = _build_app()
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session
        token = create_email_verification_token(user.id)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get(f"/api/auth/verify/{token}")

        assert response.status_code == 403


class TestResendVerificationRoute:
    @pytest.mark.asyncio
    async def test_resend_sends_email_for_unverified_user(self):
        user = _make_user(email_verified=False)
        session = _mock_session_with_user(user)
        email_service = MagicMock()
        email_service.send_verification_email = AsyncMock()
        app = _build_app(email_service=email_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/resend-verification",
                json={"email": user.email},
            )

        assert response.status_code == 202
        email_service.send_verification_email.assert_awaited_once()
        call_args = email_service.send_verification_email.call_args
        assert call_args.args[0] == user.email
        assert "/verify/" in call_args.args[1]

    @pytest.mark.asyncio
    async def test_resend_silently_skips_for_already_verified_user(self):
        user = _make_user(email_verified=True)
        session = _mock_session_with_user(user)
        email_service = MagicMock()
        email_service.send_verification_email = AsyncMock()
        app = _build_app(email_service=email_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/resend-verification",
                json={"email": user.email},
            )

        assert response.status_code == 202
        email_service.send_verification_email.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_resend_silently_skips_for_unknown_email(self):
        session = _mock_session_with_user(None)
        email_service = MagicMock()
        email_service.send_verification_email = AsyncMock()
        app = _build_app(email_service=email_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/resend-verification",
                json={"email": "nobody@example.com"},
            )

        assert response.status_code == 202
        email_service.send_verification_email.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_resend_rejects_invalid_email(self):
        session = _mock_session_with_user(None)
        app = _build_app(email_service=MagicMock())
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.post(
                "/api/auth/resend-verification",
                json={"email": "not-an-email"},
            )

        assert response.status_code == 422


class TestEmailServiceDevMode:
    @pytest.mark.asyncio
    async def test_logs_instead_of_sending_when_smtp_unconfigured(self, caplog, monkeypatch):
        from swarm.integrations.email.config import EmailConfig
        from swarm.integrations.email.service import EmailService

        monkeypatch.setenv("SWARM_SMTP_HOST", "")
        monkeypatch.setenv("SWARM_SMTP_USERNAME", "")
        monkeypatch.setenv("SWARM_SMTP_PASSWORD", "")
        config = EmailConfig()
        service = EmailService(config)
        assert service.is_configured is False

        with caplog.at_level("INFO", logger="swarm.integrations.email.service"):
            await service.send_verification_email("to@example.com", "https://swarm.example/verify/abc")

        assert any("to@example.com" in rec.message for rec in caplog.records)
        assert any("https://swarm.example/verify/abc" in rec.message for rec in caplog.records)

    def test_is_configured_true_when_all_smtp_fields_set(self, monkeypatch):
        from swarm.integrations.email.config import EmailConfig
        from swarm.integrations.email.service import EmailService

        monkeypatch.setenv("SWARM_SMTP_HOST", "smtp.example.com")
        monkeypatch.setenv("SWARM_SMTP_USERNAME", "user")
        monkeypatch.setenv("SWARM_SMTP_PASSWORD", "secret")
        config = EmailConfig()
        assert EmailService(config).is_configured is True

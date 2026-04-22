import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import jwt
import pytest
from fastapi import HTTPException

from swarm.api.auth.config import AuthConfig
from swarm.api.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from swarm.database.models.user import User, UserRole

TEST_SECRET = "a" * 32
TEST_ALGORITHM = "HS256"


# ---------------------------------------------------------------------------
# AuthConfig
# ---------------------------------------------------------------------------
class TestAuthConfig:
    def test_valid_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        config = AuthConfig()
        assert config.jwt_secret_key == TEST_SECRET
        assert config.jwt_algorithm == "HS256"
        assert config.access_token_expire_minutes == 30

    def test_short_secret_rejected(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", "tooshort")
        with pytest.raises(ValueError, match="at least 32 characters"):
            AuthConfig()

    def test_missing_secret_rejected(self, monkeypatch):
        monkeypatch.delenv("SWARM_JWT_SECRET_KEY", raising=False)
        with pytest.raises(Exception):
            AuthConfig(_env_file=None)

    def test_invalid_expiry_rejected(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        monkeypatch.setenv("SWARM_JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "0")
        with pytest.raises(ValueError, match="positive integer"):
            AuthConfig()

    def test_negative_expiry_rejected(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        monkeypatch.setenv("SWARM_JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "-5")
        with pytest.raises(ValueError, match="positive integer"):
            AuthConfig()


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------
class TestPasswordHashing:
    def test_hash_returns_bcrypt_format(self):
        hashed = hash_password("mysecretpass")
        assert hashed.startswith("$2b$")

    def test_verify_correct_password(self):
        hashed = hash_password("mysecretpass")
        assert verify_password("mysecretpass", hashed) is True

    def test_verify_wrong_password(self):
        hashed = hash_password("mysecretpass")
        assert verify_password("wrongpass", hashed) is False

    def test_different_hashes_for_same_password(self):
        h1 = hash_password("samepass")
        h2 = hash_password("samepass")
        assert h1 != h2  # different salts


# ---------------------------------------------------------------------------
# JWT tokens
# ---------------------------------------------------------------------------
class TestJWT:
    @pytest.fixture(autouse=True)
    def _mock_auth_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def test_create_returns_string(self):
        token = create_access_token("user-123", "user")
        assert isinstance(token, str)

    def test_roundtrip_payload(self):
        uid = str(uuid.uuid4())
        token = create_access_token(uid, "admin")
        payload = decode_access_token(token)
        assert payload["sub"] == uid
        assert payload["role"] == "admin"
        assert "exp" in payload
        assert "iat" in payload

    def test_expired_token_rejected(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

        config = get_auth_config()
        past = datetime.now(timezone.utc) - timedelta(hours=1)
        payload = {
            "sub": "user-123",
            "role": "user",
            "exp": past,
            "iat": past - timedelta(hours=1),
        }
        token = jwt.encode(payload, config.jwt_secret_key, algorithm=config.jwt_algorithm)
        with pytest.raises(HTTPException) as exc_info:
            decode_access_token(token)
        assert exc_info.value.status_code == 401
        assert "expired" in exc_info.value.detail.lower()

    def test_tampered_token_rejected(self):
        token = create_access_token("user-123", "user")
        tampered = token[:-4] + "XXXX"
        with pytest.raises(HTTPException) as exc_info:
            decode_access_token(tampered)
        assert exc_info.value.status_code == 401

    def test_wrong_secret_rejected(self):
        payload = {
            "sub": "user-123",
            "role": "user",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
            "iat": datetime.now(timezone.utc),
        }
        token = jwt.encode(payload, "wrong_secret_key_that_is_32_chars!", algorithm=TEST_ALGORITHM)
        with pytest.raises(HTTPException) as exc_info:
            decode_access_token(token)
        assert exc_info.value.status_code == 401


# ---------------------------------------------------------------------------
# Auth dependencies
# ---------------------------------------------------------------------------
class TestAuthDependencies:
    @pytest.fixture(autouse=True)
    def _mock_auth_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _make_user(self, role=UserRole.USER, is_active=True):
        return User(
            id=uuid.uuid4(),
            email="test@example.com",
            password_hash="$2b$12$fakehash",
            role=role,
            is_active=is_active,
        )

    @staticmethod
    def _make_request(cookies=None):
        req = MagicMock()
        req.cookies = cookies or {}
        return req

    @pytest.mark.asyncio
    async def test_get_current_user_valid(self):
        from swarm.api.auth.dependencies import get_current_user

        user = self._make_user()
        token = create_access_token(str(user.id), user.role.value)

        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = user
        mock_session = AsyncMock()
        mock_session.execute.return_value = mock_result

        result = await get_current_user(
            request=self._make_request(),
            bearer_token=token,
            session=mock_session,
        )
        assert result.id == user.id
        assert result.email == "test@example.com"

    @pytest.mark.asyncio
    async def test_get_current_user_invalid_token(self):
        from swarm.api.auth.dependencies import get_current_user

        mock_session = AsyncMock()
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(
                request=self._make_request(),
                bearer_token="invalid.jwt.token",
                session=mock_session,
            )
        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_get_current_user_nonexistent(self):
        from swarm.api.auth.dependencies import get_current_user

        token = create_access_token(str(uuid.uuid4()), "user")

        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        mock_session = AsyncMock()
        mock_session.execute.return_value = mock_result

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(
                request=self._make_request(),
                bearer_token=token,
                session=mock_session,
            )
        assert exc_info.value.status_code == 401
        assert "not found" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_get_current_user_deactivated(self):
        from swarm.api.auth.dependencies import get_current_user

        user = self._make_user(is_active=False)
        token = create_access_token(str(user.id), user.role.value)

        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = user
        mock_session = AsyncMock()
        mock_session.execute.return_value = mock_result

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(
                request=self._make_request(),
                bearer_token=token,
                session=mock_session,
            )
        assert exc_info.value.status_code == 403
        assert "deactivated" in exc_info.value.detail.lower()

    @pytest.mark.asyncio
    async def test_require_admin_rejects_regular_user(self):
        from swarm.api.auth.dependencies import require_admin

        user = self._make_user(role=UserRole.USER)
        with pytest.raises(HTTPException) as exc_info:
            await require_admin(user=user)
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_require_admin_allows_admin(self):
        from swarm.api.auth.dependencies import require_admin

        user = self._make_user(role=UserRole.ADMIN)
        result = await require_admin(user=user)
        assert result.role == UserRole.ADMIN

    @pytest.mark.asyncio
    async def test_require_admin_allows_super_admin(self):
        from swarm.api.auth.dependencies import require_admin

        user = self._make_user(role=UserRole.SUPER_ADMIN)
        result = await require_admin(user=user)
        assert result.role == UserRole.SUPER_ADMIN

    @pytest.mark.asyncio
    async def test_require_super_admin_rejects_admin(self):
        from swarm.api.auth.dependencies import require_super_admin

        user = self._make_user(role=UserRole.ADMIN)
        with pytest.raises(HTTPException) as exc_info:
            await require_super_admin(user=user)
        assert exc_info.value.status_code == 403

    @pytest.mark.asyncio
    async def test_require_super_admin_allows_super_admin(self):
        from swarm.api.auth.dependencies import require_super_admin

        user = self._make_user(role=UserRole.SUPER_ADMIN)
        result = await require_super_admin(user=user)
        assert result.role == UserRole.SUPER_ADMIN


# ---------------------------------------------------------------------------
# User model defaults
# ---------------------------------------------------------------------------
class TestUserModel:
    def test_default_role_is_user(self):
        user = User(
            email="test@example.com",
            password_hash="$2b$12$fakehash",
        )
        assert user.role == UserRole.USER

    def test_default_is_active(self):
        user = User(
            email="test@example.com",
            password_hash="$2b$12$fakehash",
        )
        assert user.is_active is True

    def test_display_name_optional(self):
        user = User(
            email="test@example.com",
            password_hash="$2b$12$fakehash",
        )
        assert user.display_name is None

    def test_display_name_set(self):
        user = User(
            email="test@example.com",
            password_hash="$2b$12$fakehash",
            display_name="John Doe",
        )
        assert user.display_name == "John Doe"

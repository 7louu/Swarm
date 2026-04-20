import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.auth.security import create_access_token, hash_password
from swarm.api.routes.chat import router
from swarm.database.models.user import User, UserRole

TEST_SECRET = "a" * 32
_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _make_user(
    role: UserRole = UserRole.USER,
    is_active: bool = True,
    user_id: uuid.UUID | None = None,
) -> User:
    return User(
        id=user_id or uuid.uuid4(),
        email="chatuser@example.com",
        password_hash=hash_password("testpassword"),
        display_name=None,
        role=role,
        is_active=is_active,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_token(user: User) -> str:
    return create_access_token(str(user.id), user.role.value)


def _mock_db_session(user: User | None) -> AsyncMock:
    mock_result = MagicMock()
    mock_result.scalars.return_value.first.return_value = user
    session = AsyncMock()
    session.execute.return_value = mock_result
    return session


def _build_app(
    redis_store: AsyncMock | None = None,
    conversation_service: AsyncMock | None = None,
) -> FastAPI:
    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.state.redis_store = redis_store or AsyncMock()
    app.state.conversation_service = conversation_service or AsyncMock()
    return app


def _make_redis_store() -> AsyncMock:
    store = AsyncMock()
    store.get_session.return_value = None
    store.get_messages.return_value = []
    store.get_current_agent.return_value = None
    store.get_user_sessions.return_value = []
    store.create_session = AsyncMock()
    store.add_user_session = AsyncMock()
    store.remove_user_session = AsyncMock()
    store.delete_conversation = AsyncMock()
    return store


# ---------------------------------------------------------------------------
# Create Session
# ---------------------------------------------------------------------------


class TestCreateSession:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_create_session_returns_201(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        app = _build_app(redis_store=redis_store)

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/session",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 201
        data = resp.json()
        assert data["session_id"].startswith("web:")
        assert "created_at" in data

    @pytest.mark.asyncio
    async def test_create_session_stores_in_redis(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        app = _build_app(redis_store=redis_store)

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            await ac.post(
                "/api/chat/session",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        redis_store.create_session.assert_called_once()
        redis_store.add_user_session.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_session_401_without_token(self):
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: _mock_db_session(None)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post("/api/chat/session")

        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# List Sessions
# ---------------------------------------------------------------------------


class TestListSessions:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_list_sessions_returns_user_sessions(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        now_iso = datetime.now(timezone.utc).isoformat()
        redis_store.get_user_sessions.return_value = [
            {"session_id": "web:aaa", "created_at": 1713600000.0},
        ]
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": now_iso,
        }

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/sessions",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert len(data["sessions"]) == 1
        assert data["sessions"][0]["session_id"] == "web:aaa"

    @pytest.mark.asyncio
    async def test_list_sessions_empty(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_user_sessions.return_value = []

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/sessions",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        assert resp.json()["sessions"] == []

    @pytest.mark.asyncio
    async def test_list_sessions_skips_expired(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        redis_store.get_user_sessions.return_value = [
            {"session_id": "web:expired", "created_at": 1713600000.0},
        ]
        redis_store.get_session.return_value = None

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/sessions",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        assert resp.json()["sessions"] == []

    @pytest.mark.asyncio
    async def test_list_sessions_401_without_token(self):
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: _mock_db_session(None)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get("/api/chat/sessions")

        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Get History
# ---------------------------------------------------------------------------


class TestGetHistory:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_get_history_returns_messages(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        redis_store.get_messages.return_value = [
            {"type": "human", "content": "Hello", "timestamp": "2026-04-20T10:00:00"},
            {"type": "ai", "content": "Hi!", "timestamp": "2026-04-20T10:00:01", "name": "tech_support"},
        ]
        redis_store.get_current_agent.return_value = "tech_support"

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/history/web:abc123",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"] == "web:abc123"
        assert data["current_agent"] == "tech_support"
        assert len(data["messages"]) == 2
        assert data["messages"][0]["type"] == "human"
        assert data["messages"][1]["agent_name"] == "tech_support"

    @pytest.mark.asyncio
    async def test_get_history_empty(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        redis_store.get_messages.return_value = []
        redis_store.get_current_agent.return_value = None

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/history/web:abc123",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["messages"] == []
        assert data["current_agent"] is None

    @pytest.mark.asyncio
    async def test_get_history_404_session_not_found(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = None

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/history/web:nonexistent",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_get_history_403_wrong_user(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        redis_store.get_session.return_value = {
            "user_id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/history/web:other",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_get_history_401_without_token(self):
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: _mock_db_session(None)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get("/api/chat/history/web:abc")

        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Send Message
# ---------------------------------------------------------------------------


class TestSendMessage:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_send_message_returns_response(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        conv_service = AsyncMock()
        conv_service.handle_web_message.return_value = {
            "agent_name": "tech_support",
            "content": "I can help with that.",
            "classification": "tech_support",
            "session_id": "web:msg-test",
            "transfer_occurred": False,
        }

        app = _build_app(redis_store=redis_store, conversation_service=conv_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/message",
                json={"session_id": "web:msg-test", "message": "Help me"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["agent_name"] == "tech_support"
        assert data["content"] == "I can help with that."
        assert data["classification"] == "tech_support"
        assert data["session_id"] == "web:msg-test"
        assert data["transfer_occurred"] is False
        assert "timestamp" in data

    @pytest.mark.asyncio
    async def test_send_message_calls_handle_web_message(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        conv_service = AsyncMock()
        conv_service.handle_web_message.return_value = {
            "agent_name": "router",
            "content": "",
            "classification": "",
            "session_id": "web:call-test",
            "transfer_occurred": False,
        }

        app = _build_app(redis_store=redis_store, conversation_service=conv_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            await ac.post(
                "/api/chat/message",
                json={"session_id": "web:call-test", "message": "Hello"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        conv_service.handle_web_message.assert_called_once_with("web:call-test", "Hello")

    @pytest.mark.asyncio
    async def test_send_message_404_session_not_found(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = None

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/message",
                json={"session_id": "web:gone", "message": "Hello"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_send_message_403_wrong_user(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/message",
                json={"session_id": "web:other", "message": "Hello"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_send_message_422_empty_message(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/message",
                json={"session_id": "web:test", "message": ""},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_send_message_422_message_too_long(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/message",
                json={"session_id": "web:test", "message": "x" * 4001},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_send_message_401_without_token(self):
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: _mock_db_session(None)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/message",
                json={"session_id": "web:test", "message": "Hello"},
            )

        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Delete Session
# ---------------------------------------------------------------------------


class TestDeleteSession:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_delete_session_returns_204(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.delete(
                "/api/chat/session/web:del-test",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 204

    @pytest.mark.asyncio
    async def test_delete_session_calls_redis_cleanup(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            await ac.delete(
                "/api/chat/session/web:del-test",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        redis_store.delete_conversation.assert_called_once_with("web:del-test")
        redis_store.remove_user_session.assert_called_once_with(str(user.id), "web:del-test")

    @pytest.mark.asyncio
    async def test_delete_session_404_not_found(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = None

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.delete(
                "/api/chat/session/web:gone",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_session_403_wrong_user(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.delete(
                "/api/chat/session/web:other",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_delete_session_401_without_token(self):
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: _mock_db_session(None)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.delete("/api/chat/session/web:test")

        assert resp.status_code == 401

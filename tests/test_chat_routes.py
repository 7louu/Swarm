import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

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
    agent_graph: AsyncMock | None = None,
    checkpointer: AsyncMock | None = None,
    turn_registry=None,
) -> FastAPI:
    from swarm.api.services.turn_registry import TurnRegistry

    app = FastAPI()
    app.include_router(router, prefix="/api")
    app.state.redis_store = redis_store or AsyncMock()
    app.state.conversation_service = conversation_service or AsyncMock()
    app.state.agent_graph = agent_graph or _make_empty_agent_graph()
    app.state.checkpointer = checkpointer if checkpointer is not None else AsyncMock()
    app.state.turn_registry = turn_registry if turn_registry is not None else TurnRegistry()
    return app


def _make_empty_agent_graph() -> AsyncMock:
    graph = AsyncMock()
    snap = MagicMock()
    snap.values = {}
    graph.aget_state = AsyncMock(return_value=snap)
    return graph


def _make_state_snapshot(
    *, messages: list, current_agent: str | None = None, agent_trail: list | None = None
) -> MagicMock:
    snap = MagicMock()
    snap.values = {
        "messages": messages,
        "current_agent": current_agent,
        "agent_trail": agent_trail or [],
    }
    return snap


def _make_redis_store() -> AsyncMock:
    store = AsyncMock()
    store.get_session.return_value = None
    store.get_user_sessions.return_value = []
    store.get_sessions_batch = AsyncMock(return_value=[])
    store.create_session = AsyncMock()
    store.add_user_session = AsyncMock()
    store.remove_user_session = AsyncMock()
    store.remove_user_sessions_batch = AsyncMock()
    store.delete_session = AsyncMock()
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
        assert data["session_id"].startswith("web-")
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
        redis_store.get_sessions_batch.return_value = [
            {"user_id": str(user.id), "created_at": now_iso},
        ]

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
        redis_store.get_sessions_batch.return_value = [None]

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
    async def test_list_sessions_prunes_stale_entries(self):
        """M11: stale sorted-set entries (session hash expired via TTL) are
        removed with a single batch ZREM call so they do not accumulate."""
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        redis_store.get_user_sessions.return_value = [
            {"session_id": "web:live", "created_at": 1713600000.0},
            {"session_id": "web:dead1", "created_at": 1713600001.0},
            {"session_id": "web:dead2", "created_at": 1713600002.0},
        ]
        now_iso = datetime.now(timezone.utc).isoformat()
        redis_store.get_sessions_batch.return_value = [
            {"user_id": str(user.id), "created_at": now_iso},
            None,
            None,
        ]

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
        assert data["sessions"][0]["session_id"] == "web:live"
        redis_store.remove_user_sessions_batch.assert_awaited_once_with(str(user.id), ["web:dead1", "web:dead2"])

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
        graph = AsyncMock()
        graph.aget_state = AsyncMock(
            return_value=_make_state_snapshot(
                messages=[
                    HumanMessage(content="Hello"),
                    AIMessage(content="Hi!", name="tech_support"),
                ],
                current_agent="tech_support",
            )
        )

        app = _build_app(redis_store=redis_store, agent_graph=graph)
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
        assert data["messages"][0]["type"] == "user"
        assert data["messages"][1]["type"] == "assistant"
        assert data["messages"][1]["agent_name"] == "tech_support"
        # Checkpointer is called with the right thread_id.
        graph.aget_state.assert_awaited_once()
        cfg = graph.aget_state.await_args.args[0]
        assert cfg["configurable"]["thread_id"] == "web:abc123"
        assert cfg["configurable"]["checkpoint_ns"] == ""

    @pytest.mark.asyncio
    async def test_get_history_skips_internal_message_types(self):
        # SystemMessage / ToolMessage are internal and never surfaced.
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        graph = AsyncMock()
        graph.aget_state = AsyncMock(
            return_value=_make_state_snapshot(
                messages=[
                    SystemMessage(content="system prompt"),
                    HumanMessage(content="Hi"),
                    AIMessage(content="Hello"),
                ],
                current_agent="supervisor",
            )
        )
        app = _build_app(redis_store=redis_store, agent_graph=graph)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/history/web:abc123",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )
        assert resp.status_code == 200
        data = resp.json()
        types = [m["type"] for m in data["messages"]]
        assert types == ["user", "assistant"]

    @pytest.mark.asyncio
    async def test_get_history_surfaces_trail(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        agent_trail = [
            {
                "hop": 1,
                "from_agent": None,
                "to_agent": "sales",
                "reason": "intent_sales",
                "ts": "2026-05-02T00:00:00",
            },
            {
                "hop": 2,
                "from_agent": "sales",
                "to_agent": "project_manager",
                "reason": "needs_pm",
                "ts": "2026-05-02T00:00:01",
            },
        ]
        graph = AsyncMock()
        graph.aget_state = AsyncMock(
            return_value=_make_state_snapshot(
                messages=[
                    HumanMessage(content="Pricing & timeline?"),
                    AIMessage(content="Timeline is 2 weeks.", name="project_manager"),
                ],
                current_agent="project_manager",
                agent_trail=agent_trail,
            )
        )

        app = _build_app(redis_store=redis_store, agent_graph=graph)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/history/web:abc123",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        data = resp.json()
        # User row carries no trail; assistant row carries the wire-shaped trail.
        assert data["messages"][0]["trail"] is None
        wire_trail = data["messages"][1]["trail"]
        assert wire_trail is not None
        assert len(wire_trail) == 2
        assert wire_trail[0] == {
            "hop": 1,
            "from": None,
            "to": "sales",
            "reason": "intent_sales",
            "ts": "2026-05-02T00:00:00",
        }
        assert wire_trail[1]["from"] == "sales"
        assert wire_trail[1]["to"] == "project_manager"

    @pytest.mark.asyncio
    async def test_get_history_empty(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()

        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        # Fresh thread -> snapshot with empty `values`.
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
            "agent_name": "supervisor",
            "content": "",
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

        conv_service.handle_web_message.assert_called_once_with("web:call-test", "Hello", user_id=user.id)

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
        checkpointer = AsyncMock()

        app = _build_app(redis_store=redis_store, checkpointer=checkpointer)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            await ac.delete(
                "/api/chat/session/web:del-test",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        redis_store.delete_session.assert_called_once_with("web:del-test")
        redis_store.remove_user_session.assert_called_once_with(str(user.id), "web:del-test")
        checkpointer.adelete_thread.assert_awaited_once_with("web:del-test")

    @pytest.mark.asyncio
    async def test_delete_session_skips_checkpointer_when_none(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        app = _build_app(redis_store=redis_store, checkpointer=None)
        # Force the attribute to None (degraded boot).
        app.state.checkpointer = None
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.delete(
                "/api/chat/session/web:del-test",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 204
        redis_store.delete_session.assert_called_once_with("web:del-test")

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


# ---------------------------------------------------------------------------
# _derive_title
# ---------------------------------------------------------------------------


class TestDeriveTitle:
    def test_short_message_returned_as_is(self):
        from swarm.api.routes.chat import _derive_title

        assert _derive_title("Hello world") == "Hello world"

    def test_exactly_max_length_not_truncated(self):
        from swarm.api.routes.chat import _derive_title

        msg = "a" * 50
        assert _derive_title(msg) == msg

    def test_over_limit_truncates_at_word_boundary(self):
        from swarm.api.routes.chat import _derive_title

        msg = "The quick brown fox jumps over the lazy dog and then some extra words"
        result = _derive_title(msg)
        assert len(result) <= 50
        assert not result.endswith(" ")

    def test_over_limit_no_space_truncates_hard(self):
        from swarm.api.routes.chat import _derive_title

        msg = "a" * 60
        assert _derive_title(msg) == "a" * 50

    def test_strips_leading_trailing_whitespace(self):
        from swarm.api.routes.chat import _derive_title

        assert _derive_title("  hello  ") == "hello"


# ---------------------------------------------------------------------------
# Create Session — title field
# ---------------------------------------------------------------------------


class TestCreateSessionTitle:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_create_session_without_title_stores_none(self):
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
        assert resp.json()["title"] is None
        stored_data = redis_store.create_session.call_args[0][1]
        assert stored_data["title"] is None

    @pytest.mark.asyncio
    async def test_create_session_with_title_persists_title(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        app = _build_app(redis_store=redis_store)

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/session",
                json={"title": "My new chat"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 201
        assert resp.json()["title"] == "My new chat"
        stored_data = redis_store.create_session.call_args[0][1]
        assert stored_data["title"] == "My new chat"

    @pytest.mark.asyncio
    async def test_create_session_title_too_long_returns_422(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/session",
                json={"title": "x" * 101},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# List Sessions — title field
# ---------------------------------------------------------------------------


class TestListSessionsTitle:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_list_sessions_includes_title(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        now_iso = datetime.now(timezone.utc).isoformat()
        redis_store.get_user_sessions.return_value = [
            {"session_id": "web:aaa", "created_at": 1713600000.0},
        ]
        redis_store.get_sessions_batch.return_value = [
            {
                "user_id": str(user.id),
                "created_at": now_iso,
                "title": "Support issue with login",
            }
        ]

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/sessions",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        assert resp.json()["sessions"][0]["title"] == "Support issue with login"

    @pytest.mark.asyncio
    async def test_list_sessions_title_none_when_not_set(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        now_iso = datetime.now(timezone.utc).isoformat()
        redis_store.get_user_sessions.return_value = [
            {"session_id": "web:bbb", "created_at": 1713600000.0},
        ]
        redis_store.get_sessions_batch.return_value = [{"user_id": str(user.id), "created_at": now_iso}]

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.get(
                "/api/chat/sessions",
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        assert resp.json()["sessions"][0]["title"] is None


# ---------------------------------------------------------------------------
# Send Message — title derivation
# ---------------------------------------------------------------------------


class TestSendMessageTitle:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    def _conv_service_stub(self, session_id: str) -> AsyncMock:
        svc = AsyncMock()
        svc.handle_web_message.return_value = {
            "agent_name": "tech_support",
            "content": "Got it.",
            "session_id": session_id,
            "transfer_occurred": False,
        }
        return svc

    @pytest.mark.asyncio
    async def test_first_message_derives_title(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": None,
        }
        redis_store.update_session_title = AsyncMock()

        app = _build_app(
            redis_store=redis_store,
            conversation_service=self._conv_service_stub("web:t1"),
        )
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/message",
                json={"session_id": "web:t1", "message": "Help me log in please"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["session_title"] == "Help me log in please"
        redis_store.update_session_title.assert_called_once_with("web:t1", "Help me log in please")

    @pytest.mark.asyncio
    async def test_subsequent_message_does_not_re_derive_title(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": "Already set",
        }
        redis_store.update_session_title = AsyncMock()

        app = _build_app(
            redis_store=redis_store,
            conversation_service=self._conv_service_stub("web:t2"),
        )
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/message",
                json={"session_id": "web:t2", "message": "Follow-up question"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        assert resp.json()["session_title"] is None
        redis_store.update_session_title.assert_not_called()

    @pytest.mark.asyncio
    async def test_long_message_derives_truncated_title(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": None,
        }
        redis_store.update_session_title = AsyncMock()

        long_msg = "I need help with something very specific about my account settings"
        app = _build_app(
            redis_store=redis_store,
            conversation_service=self._conv_service_stub("web:t3"),
        )
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/message",
                json={"session_id": "web:t3", "message": long_msg},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        derived = resp.json()["session_title"]
        assert derived is not None
        assert len(derived) <= 50


# ---------------------------------------------------------------------------
# Rename Session
# ---------------------------------------------------------------------------


class TestRenameSession:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @pytest.mark.asyncio
    async def test_rename_session_returns_updated_title(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        now_iso = datetime.now(timezone.utc).isoformat()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": now_iso,
            "title": "Old title",
        }
        redis_store.update_session_title = AsyncMock()

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.patch(
                "/api/chat/session/web:ren/title",
                json={"title": "New title"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "New title"
        assert data["session_id"] == "web:ren"
        redis_store.update_session_title.assert_called_once_with("web:ren", "New title")

    @pytest.mark.asyncio
    async def test_rename_session_404_not_found(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = None

        app = _build_app(redis_store=redis_store)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.patch(
                "/api/chat/session/web:gone/title",
                json={"title": "New title"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_rename_session_403_wrong_user(self):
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
            resp = await ac.patch(
                "/api/chat/session/web:other/title",
                json={"title": "Steal it"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_rename_session_422_empty_title(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.patch(
                "/api/chat/session/web:test/title",
                json={"title": ""},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_rename_session_422_title_too_long(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.patch(
                "/api/chat/session/web:test/title",
                json={"title": "x" * 101},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_rename_session_401_without_token(self):
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: _mock_db_session(None)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.patch(
                "/api/chat/session/web:test/title",
                json={"title": "No token"},
            )

        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Stream Message
# ---------------------------------------------------------------------------


class TestStreamMessage:
    @pytest.fixture(autouse=True)
    def _mock_config(self, monkeypatch):
        monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
        from swarm.api.auth.config import get_auth_config

        get_auth_config.cache_clear()

    @staticmethod
    async def _gen_events(events: list[dict]):
        for ev in events:
            yield ev

    def _conv_service_with_events(self, events: list[dict]) -> AsyncMock:
        conv = AsyncMock()
        conv.stream_web_message = MagicMock(return_value=TestStreamMessage._gen_events(events))
        return conv

    @staticmethod
    def _parse_sse(text: str) -> list[tuple[str, dict]]:
        out: list[tuple[str, dict]] = []
        for block in text.split("\n\n"):
            block = block.strip()
            if not block:
                continue
            event_name = ""
            data_str = ""
            for line in block.splitlines():
                if line.startswith("event:"):
                    event_name = line.split(":", 1)[1].strip()
                elif line.startswith("data:"):
                    data_str = line.split(":", 1)[1].strip()
            if event_name:
                import json as _json

                out.append((event_name, _json.loads(data_str) if data_str else {}))
        return out

    @pytest.mark.asyncio
    async def test_stream_emits_session_title_when_untitled(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": None,
        }
        conv_service = self._conv_service_with_events([{"event": "done", "data": {"final_agent": "supervisor"}}])
        app = _build_app(redis_store=redis_store, conversation_service=conv_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/stream",
                json={"session_id": "web:s2", "message": "First message ever"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        events = self._parse_sse(resp.text)
        assert events[0][0] == "session_title"
        assert events[0][1]["title"] == "First message ever"
        redis_store.update_session_title.assert_called_once()

    @pytest.mark.asyncio
    async def test_stream_passes_through_error_event(self):
        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": "x",
        }
        conv_service = self._conv_service_with_events(
            [
                {"event": "ack", "data": {"session_id": "web:s3"}},
                {
                    "event": "error",
                    "data": {"code": "llm_unavailable", "message": "boom", "retriable": True},
                },
            ]
        )
        app = _build_app(redis_store=redis_store, conversation_service=conv_service)
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/stream",
                json={"session_id": "web:s3", "message": "hi"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        events = self._parse_sse(resp.text)
        assert any(name == "error" and data["code"] == "llm_unavailable" for name, data in events)

    @pytest.mark.asyncio
    async def test_stream_401_without_token(self):
        app = _build_app()

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: _mock_db_session(None)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/stream",
                json={"session_id": "web:s4", "message": "hi"},
            )

        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_stream_registers_task_in_turn_registry(self):
        from swarm.api.services.turn_registry import TurnRegistry

        user = _make_user()
        db_session = _mock_db_session(user)
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": "x",
        }

        seen_active: dict[str, bool] = {}

        async def _events_with_probe():
            seen_active["mid"] = registry.is_active("web:reg-1")
            yield {"event": "ack", "data": {}}
            yield {"event": "done", "data": {"final_agent": "supervisor"}}

        conv_service = AsyncMock()
        conv_service.stream_web_message = MagicMock(return_value=_events_with_probe())

        registry = TurnRegistry()
        app = _build_app(
            redis_store=redis_store,
            conversation_service=conv_service,
            turn_registry=registry,
        )
        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = lambda: db_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            resp = await ac.post(
                "/api/chat/stream",
                json={"session_id": "web:reg-1", "message": "hi"},
                headers={"Authorization": f"Bearer {_make_token(user)}"},
            )

        assert resp.status_code == 200
        assert seen_active.get("mid") is True
        assert registry.is_active("web:reg-1") is False

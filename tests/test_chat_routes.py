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
# WebSocket Chat
# ---------------------------------------------------------------------------


class TestWebSocketChat:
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
        conv.stream_web_message = MagicMock(return_value=TestWebSocketChat._gen_events(events))
        conv.resume_web_message = MagicMock(return_value=TestWebSocketChat._gen_events(events))
        return conv

    @staticmethod
    def _drain_events(ws, until_event: str, max_events: int = 50) -> list[dict]:
        """Receive frames until we see `until_event` or hit the cap."""
        out: list[dict] = []
        for _ in range(max_events):
            frame = ws.receive_json()
            out.append(frame)
            if frame.get("event") == until_event:
                break
        return out

    def _ws_client(self, app, user: User | None):
        from fastapi.testclient import TestClient

        from swarm.database.session import get_session as db_get_session

        db_session = _mock_db_session(user)

        async def _override():
            yield db_session

        app.dependency_overrides[db_get_session] = _override
        client = TestClient(app)
        cookies = {}
        if user is not None:
            from swarm.api.auth.config import get_auth_config

            cookies[get_auth_config().cookie_name] = _make_token(user)
        return client, cookies

    def test_ws_emits_session_title_when_untitled(self):
        user = _make_user()
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": None,
        }
        conv_service = self._conv_service_with_events([{"event": "done", "data": {"final_agent": "supervisor"}}])
        app = _build_app(redis_store=redis_store, conversation_service=conv_service)
        client, cookies = self._ws_client(app, user)

        with client.websocket_connect("/api/chat/ws/web:s2", cookies=cookies) as ws:
            ws.send_json({"type": "message", "content": "First message ever"})
            events = self._drain_events(ws, until_event="done")

        assert events[0]["event"] == "session_title"
        assert events[0]["data"]["title"] == "First message ever"
        redis_store.update_session_title.assert_called()

    def test_ws_passes_through_error_event(self):
        user = _make_user()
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
        client, cookies = self._ws_client(app, user)

        with client.websocket_connect("/api/chat/ws/web:s3", cookies=cookies) as ws:
            ws.send_json({"type": "message", "content": "hi"})
            events = self._drain_events(ws, until_event="error")

        codes = [e["data"].get("code") for e in events if e["event"] == "error"]
        assert "llm_unavailable" in codes

    def test_ws_rejects_without_token(self):
        from starlette.websockets import WebSocketDisconnect

        app = _build_app()
        client, _ = self._ws_client(app, None)

        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect("/api/chat/ws/web:s4"):
                pass
        assert exc_info.value.code == 1008

    def test_ws_rejects_invalid_session_id(self):
        from starlette.websockets import WebSocketDisconnect

        user = _make_user()
        app = _build_app()
        client, cookies = self._ws_client(app, user)

        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect("/api/chat/ws/" + "x" * 200, cookies=cookies):
                pass
        assert exc_info.value.code == 1008

    def test_ws_rejects_session_not_owned(self):
        from starlette.websockets import WebSocketDisconnect

        user = _make_user()
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(uuid.uuid4()),  # different owner
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": "x",
        }
        app = _build_app(redis_store=redis_store)
        client, cookies = self._ws_client(app, user)

        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect("/api/chat/ws/web:other", cookies=cookies):
                pass
        assert exc_info.value.code == 1008

    def test_ws_registers_task_in_turn_registry(self):
        from swarm.api.services.turn_registry import TurnRegistry

        user = _make_user()
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": "x",
        }

        seen_active: dict[str, bool] = {}
        registry = TurnRegistry()

        async def _events_with_probe(*_args, **_kwargs):
            seen_active["mid"] = registry.is_active("web:reg-1")
            yield {"event": "ack", "data": {}}
            yield {"event": "done", "data": {"final_agent": "supervisor"}}

        conv_service = AsyncMock()
        conv_service.stream_web_message = MagicMock(side_effect=_events_with_probe)

        app = _build_app(
            redis_store=redis_store,
            conversation_service=conv_service,
            turn_registry=registry,
        )
        client, cookies = self._ws_client(app, user)

        with client.websocket_connect("/api/chat/ws/web:reg-1", cookies=cookies) as ws:
            ws.send_json({"type": "message", "content": "hi"})
            self._drain_events(ws, until_event="done")

        assert seen_active.get("mid") is True
        assert registry.is_active("web:reg-1") is False

    def test_ws_stop_cancels_in_flight_turn(self):
        user = _make_user()
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": "x",
        }

        import asyncio as _asyncio

        async def _slow_stream(*_args, **_kwargs):
            yield {"event": "ack", "data": {}}
            try:
                await _asyncio.sleep(5)
            except _asyncio.CancelledError:
                # Re-raise so the runtime knows the generator was cancelled.
                raise
            yield {"event": "done", "data": {"final_agent": "supervisor"}}

        conv_service = AsyncMock()
        conv_service.stream_web_message = MagicMock(side_effect=_slow_stream)

        app = _build_app(redis_store=redis_store, conversation_service=conv_service)
        client, cookies = self._ws_client(app, user)

        with client.websocket_connect("/api/chat/ws/web:stop-1", cookies=cookies) as ws:
            ws.send_json({"type": "message", "content": "hi"})
            ack = ws.receive_json()
            assert ack["event"] == "ack"
            ws.send_json({"type": "stop"})
            # After stop, no `done` event should arrive; the connection
            # remains open until we close it. We just verify we can close
            # cleanly.

    def test_ws_rejects_bad_payload(self):
        user = _make_user()
        redis_store = _make_redis_store()
        redis_store.get_session.return_value = {
            "user_id": str(user.id),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "title": "x",
        }
        app = _build_app(redis_store=redis_store)
        client, cookies = self._ws_client(app, user)

        with client.websocket_connect("/api/chat/ws/web:bad-1", cookies=cookies) as ws:
            ws.send_json({"type": "message"})  # missing content
            frame = ws.receive_json()
            assert frame["event"] == "error"
            assert frame["data"]["code"] == "bad_payload"

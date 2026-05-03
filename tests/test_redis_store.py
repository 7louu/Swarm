import json

import fakeredis.aioredis
import pytest
import pytest_asyncio

from swarm.memory.config import RedisStoreConfig
from swarm.memory.redis_store import RedisStore


@pytest.fixture
def config():
    return RedisStoreConfig(
        redis_host="localhost",
        redis_port=6379,
        redis_password="testpass",
        key_prefix="swarm",
        session_ttl=3600,
        cache_ttl=3600,
    )


@pytest_asyncio.fixture
async def redis_store(config):
    store = RedisStore(config)
    store._redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    yield store
    await store.close()


# ============================================================
# Lifecycle
# ============================================================


class TestLifecycle:
    @pytest.mark.asyncio
    async def test_connect_sets_redis_client(self, config):
        store = RedisStore(config)
        store._redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
        assert store._redis is not None
        await store.close()

    @pytest.mark.asyncio
    async def test_close_clears_redis_client(self, config):
        store = RedisStore(config)
        store._redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
        await store.close()
        assert store._redis is None

    @pytest.mark.asyncio
    async def test_conn_guard_raises_before_connect(self, config):
        store = RedisStore(config)
        with pytest.raises(RuntimeError, match="RedisStore is not connected"):
            await store.get_session("123")

    @pytest.mark.asyncio
    async def test_ping_returns_true(self, redis_store):
        result = await redis_store.ping()
        assert result is True


# ============================================================
# Key Namespacing
# ============================================================


class TestKeyNamespacing:
    def test_key_uses_configured_prefix(self, redis_store):
        assert redis_store._key("conv", "123", "messages") == "swarm:conv:123:messages"

    def test_key_with_custom_prefix(self):
        config = RedisStoreConfig(
            redis_host="localhost",
            redis_port=6379,
            redis_password="testpass",
            key_prefix="custom",
        )
        store = RedisStore(config)
        assert store._key("conv", "abc", "messages") == "custom:conv:abc:messages"


# ============================================================
# Conversation Domain
# ============================================================


# Conversation history (messages, current_agent, user_info, transfers) is now
# owned by the LangGraph checkpointer; RedisStore no longer exposes those APIs.


# ============================================================
# Session Domain
# ============================================================


class TestSessionDomain:
    @pytest.mark.asyncio
    async def test_create_and_get_session(self, redis_store):
        data = {"user_id": "u1", "authenticated": True}
        await redis_store.create_session("sess1", data)
        result = await redis_store.get_session("sess1")
        assert result == data

    @pytest.mark.asyncio
    async def test_get_session_returns_none(self, redis_store):
        result = await redis_store.get_session("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_delete_session(self, redis_store):
        await redis_store.create_session("sess2", {"active": True})
        await redis_store.delete_session("sess2")
        result = await redis_store.get_session("sess2")
        assert result is None

    @pytest.mark.asyncio
    async def test_set_and_get_auth_state(self, redis_store):
        await redis_store.set_auth_state("abc123", "1")
        result = await redis_store.get_auth_state("abc123")
        assert result == "1"

    @pytest.mark.asyncio
    async def test_get_auth_state_returns_none(self, redis_store):
        result = await redis_store.get_auth_state("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_delete_auth_state(self, redis_store):
        await redis_store.set_auth_state("xyz789", "1")
        await redis_store.delete_auth_state("xyz789")
        result = await redis_store.get_auth_state("xyz789")
        assert result is None


# ============================================================
# Cache Domain
# ============================================================


class TestCacheDomain:
    @pytest.mark.asyncio
    async def test_set_and_get_cached_dict(self, redis_store):
        data = {"prompt": "system prompt", "tokens": 150}
        await redis_store.set_cached("prompt:sales", data)
        result = await redis_store.get_cached("prompt:sales")
        assert result == data

    @pytest.mark.asyncio
    async def test_set_and_get_cached_list(self, redis_store):
        data = ["item1", "item2", "item3"]
        await redis_store.set_cached("list_key", data)
        result = await redis_store.get_cached("list_key")
        assert result == data

    @pytest.mark.asyncio
    async def test_set_and_get_cached_string(self, redis_store):
        await redis_store.set_cached("str_key", "plain string")
        result = await redis_store.get_cached("str_key")
        assert result == "plain string"

    @pytest.mark.asyncio
    async def test_set_and_get_cached_number(self, redis_store):
        await redis_store.set_cached("int_key", 42)
        result = await redis_store.get_cached("int_key")
        assert result == 42

        await redis_store.set_cached("float_key", 3.14)
        result = await redis_store.get_cached("float_key")
        assert result == 3.14

    @pytest.mark.asyncio
    async def test_get_cached_returns_none(self, redis_store):
        result = await redis_store.get_cached("nonexistent")
        assert result is None


# ============================================================
# TTL Behavior
# ============================================================


class TestTTLBehavior:
    @pytest.mark.asyncio
    async def test_session_key_has_ttl(self, redis_store):
        await redis_store.create_session("sess1", {"active": True})
        ttl = await redis_store._conn.ttl("swarm:session:sess1")
        assert 0 < ttl <= 3600

    @pytest.mark.asyncio
    async def test_auth_state_custom_ttl(self, redis_store):
        await redis_store.set_auth_state("state1", "1", ttl=300)
        ttl = await redis_store._conn.ttl("swarm:session:auth:state1")
        assert 0 < ttl <= 300

    @pytest.mark.asyncio
    async def test_cache_key_has_ttl(self, redis_store):
        await redis_store.set_cached("key1", "value1")
        ttl = await redis_store._conn.ttl("swarm:cache:key1")
        assert 0 < ttl <= 3600

    @pytest.mark.asyncio
    async def test_cache_custom_ttl(self, redis_store):
        await redis_store.set_cached("key2", "value2", ttl=60)
        ttl = await redis_store._conn.ttl("swarm:cache:key2")
        assert 0 < ttl <= 60


# ============================================================
# JSON Serialization
# ============================================================


class TestJsonSerialization:
    @pytest.mark.asyncio
    async def test_cache_stored_as_json(self, redis_store):
        data = {"key": "value", "nested": [1, 2, 3]}
        await redis_store.set_cached("json_test", data)
        raw = await redis_store._conn.get("swarm:cache:json_test")
        assert json.loads(raw) == data


# ============================================================
# User Session Index
# ============================================================


class TestUserSessionIndex:
    @pytest.mark.asyncio
    async def test_add_and_get_user_sessions(self, redis_store):
        await redis_store.add_user_session("user1", "web:aaa")
        await redis_store.add_user_session("user1", "web:bbb")

        sessions = await redis_store.get_user_sessions("user1")
        session_ids = [s["session_id"] for s in sessions]
        assert "web:aaa" in session_ids
        assert "web:bbb" in session_ids
        assert len(sessions) == 2

    @pytest.mark.asyncio
    async def test_get_user_sessions_ordered_newest_first(self, redis_store):
        await redis_store.add_user_session("user2", "web:old")
        await redis_store.add_user_session("user2", "web:new")

        sessions = await redis_store.get_user_sessions("user2")
        assert sessions[0]["created_at"] >= sessions[1]["created_at"]

    @pytest.mark.asyncio
    async def test_get_user_sessions_empty(self, redis_store):
        sessions = await redis_store.get_user_sessions("nobody")
        assert sessions == []

    @pytest.mark.asyncio
    async def test_remove_user_session(self, redis_store):
        await redis_store.add_user_session("user3", "web:111")
        await redis_store.add_user_session("user3", "web:222")
        await redis_store.remove_user_session("user3", "web:111")

        sessions = await redis_store.get_user_sessions("user3")
        session_ids = [s["session_id"] for s in sessions]
        assert "web:111" not in session_ids
        assert "web:222" in session_ids

    @pytest.mark.asyncio
    async def test_remove_nonexistent_session_is_noop(self, redis_store):
        await redis_store.remove_user_session("user4", "web:ghost")
        sessions = await redis_store.get_user_sessions("user4")
        assert sessions == []

    @pytest.mark.asyncio
    async def test_sessions_entry_has_created_at(self, redis_store):
        await redis_store.add_user_session("user5", "web:ts")
        sessions = await redis_store.get_user_sessions("user5")
        assert "created_at" in sessions[0]
        assert isinstance(sessions[0]["created_at"], float)

    @pytest.mark.asyncio
    async def test_sessions_isolated_per_user(self, redis_store):
        await redis_store.add_user_session("alice", "web:a1")
        await redis_store.add_user_session("bob", "web:b1")

        alice_sessions = await redis_store.get_user_sessions("alice")
        bob_sessions = await redis_store.get_user_sessions("bob")

        assert len(alice_sessions) == 1
        assert alice_sessions[0]["session_id"] == "web:a1"
        assert len(bob_sessions) == 1
        assert bob_sessions[0]["session_id"] == "web:b1"


# ============================================================
# Conversation Cleanup
# ============================================================


# Conversation cleanup is now handled by the LangGraph checkpointer's
# `adelete_thread` (called from the chat delete route) plus the existing
# `delete_session` + `remove_user_session` calls. RedisStore no longer owns
# the conversation domain.


# ============================================================
# Update Session Title
# ============================================================


class TestUpdateSessionTitle:
    @pytest.mark.asyncio
    async def test_update_title_persists_on_existing_session(self, redis_store):
        await redis_store.create_session("web:s1", {"user_id": "u1", "title": None})
        await redis_store.update_session_title("web:s1", "My first chat")
        result = await redis_store.get_session("web:s1")
        assert result["title"] == "My first chat"

    @pytest.mark.asyncio
    async def test_update_title_preserves_other_fields(self, redis_store):
        await redis_store.create_session(
            "web:s2", {"user_id": "u2", "created_at": "2026-04-22T10:00:00", "title": None}
        )
        await redis_store.update_session_title("web:s2", "Chat about billing")
        result = await redis_store.get_session("web:s2")
        assert result["user_id"] == "u2"
        assert result["created_at"] == "2026-04-22T10:00:00"
        assert result["title"] == "Chat about billing"

    @pytest.mark.asyncio
    async def test_update_title_on_missing_session_is_noop(self, redis_store):
        await redis_store.update_session_title("web:ghost", "Title for nobody")
        result = await redis_store.get_session("web:ghost")
        assert result is None

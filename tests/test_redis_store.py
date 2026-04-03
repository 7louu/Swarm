import json
import pytest
import pytest_asyncio
import fakeredis.aioredis

from swarm.memory.config import RedisStoreConfig
from swarm.memory.redis_store import RedisStore


@pytest.fixture
def config():
    return RedisStoreConfig(
        redis_host="localhost",
        redis_port=6379,
        redis_password="testpass",
        key_prefix="swarm",
        conversation_ttl=86400,
        session_ttl=3600,
        cache_ttl=3600,
        max_messages=5,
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
            await store.get_messages("123")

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


class TestConversationDomain:

    @pytest.mark.asyncio
    async def test_add_and_get_messages(self, redis_store):
        msgs = [
            {"role": "user", "content": "hello"},
            {"role": "assistant", "content": "hi"},
            {"role": "user", "content": "how are you"},
        ]
        for msg in msgs:
            await redis_store.add_message("conv1", msg)
        result = await redis_store.get_messages("conv1")
        assert result == msgs

    @pytest.mark.asyncio
    async def test_messages_capped_at_max(self, redis_store):
        for i in range(10):
            await redis_store.add_message("conv2", {"index": i})
        result = await redis_store.get_messages("conv2")
        assert len(result) == 5
        assert result[0] == {"index": 5}
        assert result[-1] == {"index": 9}

    @pytest.mark.asyncio
    async def test_get_messages_empty(self, redis_store):
        result = await redis_store.get_messages("nonexistent")
        assert result == []

    @pytest.mark.asyncio
    async def test_set_and_get_current_agent(self, redis_store):
        await redis_store.set_current_agent("conv1", "sales")
        result = await redis_store.get_current_agent("conv1")
        assert result == "sales"

    @pytest.mark.asyncio
    async def test_get_current_agent_returns_none(self, redis_store):
        result = await redis_store.get_current_agent("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_set_and_get_user_info(self, redis_store):
        info = {"name": "John", "email": "john@test.com", "tags": ["vip", "active"]}
        await redis_store.set_user_info("conv1", info)
        result = await redis_store.get_user_info("conv1")
        assert result == info

    @pytest.mark.asyncio
    async def test_get_user_info_returns_none(self, redis_store):
        result = await redis_store.get_user_info("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_add_and_get_transfer_history(self, redis_store):
        t1 = {"from": "sales", "to": "support", "reason": "escalation"}
        t2 = {"from": "support", "to": "billing", "reason": "payment issue"}
        await redis_store.add_transfer("conv1", t1)
        await redis_store.add_transfer("conv1", t2)
        result = await redis_store.get_transfer_history("conv1")
        assert result == [t1, t2]

    @pytest.mark.asyncio
    async def test_get_transfer_history_empty(self, redis_store):
        result = await redis_store.get_transfer_history("nonexistent")
        assert result == []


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
    async def test_message_key_has_ttl(self, redis_store):
        await redis_store.add_message("conv1", {"role": "user", "content": "hi"})
        ttl = await redis_store._conn.ttl("swarm:conv:conv1:messages")
        assert 0 < ttl <= 86400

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
    async def test_message_stored_as_json(self, redis_store):
        msg = {"role": "user", "content": "test"}
        await redis_store.add_message("conv1", msg)
        raw = await redis_store._conn.lrange("swarm:conv:conv1:messages", 0, -1)
        assert len(raw) == 1
        assert json.loads(raw[0]) == msg

    @pytest.mark.asyncio
    async def test_user_info_stored_as_json(self, redis_store):
        info = {"name": "Alice", "score": 99}
        await redis_store.set_user_info("conv1", info)
        raw = await redis_store._conn.get("swarm:conv:conv1:user_info")
        assert json.loads(raw) == info

    @pytest.mark.asyncio
    async def test_cache_stored_as_json(self, redis_store):
        data = {"key": "value", "nested": [1, 2, 3]}
        await redis_store.set_cached("json_test", data)
        raw = await redis_store._conn.get("swarm:cache:json_test")
        assert json.loads(raw) == data

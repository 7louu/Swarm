import pytest
from fakeredis import FakeAsyncRedis

from swarm.memory.config import RedisStoreConfig
from swarm.memory.redis_store import RedisStore


@pytest.fixture
def store():
    cfg = RedisStoreConfig(redis_password="testpassword")
    s = RedisStore(cfg)
    s._redis = FakeAsyncRedis(decode_responses=True)
    return s


@pytest.mark.unit
async def test_create_and_get_session_round_trip(store):
    await store.create_session("sess-1", {"title": "hello"})
    assert await store.get_session("sess-1") == {"title": "hello"}


@pytest.mark.unit
async def test_user_session_index_tracks_membership(store):
    await store.add_user_session("user-1", "sess-1")
    await store.add_user_session("user-1", "sess-2")
    entries = await store.get_user_sessions("user-1")
    assert {e["session_id"] for e in entries} == {"sess-1", "sess-2"}


@pytest.mark.unit
async def test_remove_user_session_clears_index(store):
    await store.add_user_session("user-1", "sess-1")
    await store.remove_user_session("user-1", "sess-1")
    assert await store.get_user_sessions("user-1") == []


@pytest.mark.unit
async def test_knowledge_checksum_round_trip(store):
    await store.set_knowledge_checksum("support", "abc123")
    assert await store.get_knowledge_checksum("support") == "abc123"

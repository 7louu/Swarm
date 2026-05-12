import pytest

from swarm.memory.config import RedisStoreConfig


@pytest.mark.unit
def test_rejects_out_of_range_port():
    with pytest.raises(ValueError, match="Redis port"):
        RedisStoreConfig(redis_password="pw", redis_port=70000)


@pytest.mark.unit
def test_rejects_empty_password():
    with pytest.raises(ValueError, match="password"):
        RedisStoreConfig(redis_password="   ")


@pytest.mark.unit
def test_strips_trailing_colon_from_key_prefix():
    cfg = RedisStoreConfig(redis_password="pw", key_prefix="custom:")
    assert cfg.key_prefix == "custom"


@pytest.mark.unit
def test_rejects_non_positive_ttl():
    with pytest.raises(ValueError, match="TTL"):
        RedisStoreConfig(redis_password="pw", session_ttl=0)

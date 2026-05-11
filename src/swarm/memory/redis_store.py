import json
import logging
import time
from typing import Optional, Union

import redis.asyncio as aioredis

from swarm.memory.config import RedisStoreConfig

JsonSerializable = Union[dict, list, str, int, float, bool, None]


class RedisStore:
    def __init__(self, config: RedisStoreConfig):
        self._config = config
        self._redis: Optional[aioredis.Redis] = None

    @property
    def _conn(self) -> aioredis.Redis:
        if self._redis is None:
            raise RuntimeError("RedisStore is not connected. Call connect() first.")
        return self._redis

    async def connect(self) -> None:
        self._redis = aioredis.Redis(
            host=self._config.redis_host,
            port=self._config.redis_port,
            password=self._config.redis_password,
            decode_responses=True,
        )
        await self.ping()
        logging.info(
            "RedisStore connected to %s:%d",
            self._config.redis_host,
            self._config.redis_port,
        )

    async def close(self) -> None:
        if self._redis:
            await self._redis.aclose()
            self._redis = None
            logging.info("RedisStore connection closed")

    async def ping(self) -> bool:
        return await self._conn.ping()

    def _key(self, *parts: str) -> str:
        return ":".join((self._config.key_prefix, *parts))

    async def get_session(self, session_id: str) -> Optional[dict]:
        key = self._key("session", session_id)
        raw = await self._conn.get(key)
        if raw is None:
            return None
        # Sliding TTL: refresh expiry on every successful read
        try:
            await self._conn.expire(key, self._config.session_ttl)
        except Exception:
            logging.exception("RedisStore: failed to refresh session TTL for %s", session_id)
        return json.loads(raw)

    async def create_session(self, session_id: str, data: dict) -> None:
        key = self._key("session", session_id)
        await self._conn.set(key, json.dumps(data), ex=self._config.session_ttl)

    async def delete_session(self, session_id: str) -> None:
        await self._conn.delete(self._key("session", session_id))

    async def get_auth_state(self, state_key: str) -> Optional[str]:
        return await self._conn.get(self._key("session", "auth", state_key))

    async def set_auth_state(self, state_key: str, value: str, ttl: Optional[int] = None) -> None:
        key = self._key("session", "auth", state_key)
        await self._conn.set(key, value, ex=ttl or self._config.session_ttl)

    async def delete_auth_state(self, state_key: str) -> None:
        await self._conn.delete(self._key("session", "auth", state_key))

    async def get_cached(self, key: str) -> Optional[JsonSerializable]:
        raw = await self._conn.get(self._key("cache", key))
        return json.loads(raw) if raw else None

    async def set_cached(self, key: str, value: JsonSerializable, ttl: Optional[int] = None) -> None:
        await self._conn.set(
            self._key("cache", key),
            json.dumps(value),
            ex=ttl or self._config.cache_ttl,
        )

    async def get_knowledge(self, domain: str) -> Optional[str]:
        raw = await self._conn.get(self._key("knowledge", domain))
        return raw if raw else None

    async def set_knowledge(self, domain: str, content: str, ttl: Optional[int] = None) -> None:
        await self._conn.set(
            self._key("knowledge", domain),
            content,
            ex=ttl or self._config.knowledge_ttl,
        )

    async def invalidate_knowledge(self, domain: str) -> None:
        await self._conn.delete(self._key("knowledge", domain))

    async def get_knowledge_checksum(self, domain: str) -> Optional[str]:
        return await self._conn.get(self._key("knowledge", "checksum", domain))

    async def set_knowledge_checksum(self, domain: str, checksum: str, ttl: Optional[int] = None) -> None:
        await self._conn.set(
            self._key("knowledge", "checksum", domain),
            checksum,
            ex=ttl or self._config.knowledge_ttl,
        )

    async def get_rag_cache(self, domain: str, query_hash: str) -> Optional[str]:
        return await self._conn.get(self._key("knowledge", "rag", domain, query_hash))

    async def set_rag_cache(self, domain: str, query_hash: str, content: str, ttl: Optional[int] = None) -> None:
        await self._conn.set(
            self._key("knowledge", "rag", domain, query_hash),
            content,
            ex=ttl or self._config.rag_cache_ttl,
        )

    async def add_user_session(self, user_id: str, session_id: str) -> None:
        key = self._key("user", user_id, "sessions")
        await self._conn.zadd(key, {session_id: time.time()})

    async def get_user_sessions(self, user_id: str) -> list[dict]:
        key = self._key("user", user_id, "sessions")
        entries = await self._conn.zrevrangebyscore(key, "+inf", "-inf", withscores=True)
        return [{"session_id": session_id, "created_at": score} for session_id, score in entries]

    async def remove_user_session(self, user_id: str, session_id: str) -> None:
        key = self._key("user", user_id, "sessions")
        await self._conn.zrem(key, session_id)

    async def get_sessions_batch(self, session_ids: list[str]) -> list[Optional[dict]]:
        if not session_ids:
            return []
        keys = [self._key("session", sid) for sid in session_ids]
        results = await self._conn.mget(*keys)
        # Sliding TTL: refresh expiry for any key that returned data
        ttl = self._config.session_ttl
        live_keys = [k for k, r in zip(keys, results) if r is not None]
        if live_keys:
            try:
                pipe = self._conn.pipeline()
                for k in live_keys:
                    pipe.expire(k, ttl)
                await pipe.execute()
            except Exception:
                logging.exception("RedisStore: failed to refresh session TTLs in batch")
        return [json.loads(r) if r is not None else None for r in results]

    async def remove_user_sessions_batch(self, user_id: str, session_ids: list[str]) -> None:
        """Remove multiple entries from the user session index in one ZREM call."""
        if not session_ids:
            return
        key = self._key("user", user_id, "sessions")
        await self._conn.zrem(key, *session_ids)

    async def update_session_title(self, session_id: str, title: str) -> None:
        key = self._key("session", session_id)
        raw = await self._conn.get(key)
        if raw is None:
            return
        data = json.loads(raw)
        data["title"] = title
        # Sliding TTL: writes also refresh expiry
        await self._conn.set(key, json.dumps(data), ex=self._config.session_ttl)

    async def count_active_sessions(self) -> int:
        prefix = self._key("session") + ":"
        match = f"{prefix}*"
        total = 0
        async for raw_key in self._conn.scan_iter(match=match, count=500):
            key = raw_key if isinstance(raw_key, str) else raw_key.decode()
            if key.startswith(prefix + "auth:"):
                continue
            total += 1
        return total

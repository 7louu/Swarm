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

    async def get_messages(self, conversation_id: str) -> list[dict]:
        raw = await self._conn.lrange(self._key("conv", conversation_id, "messages"), 0, -1)
        return [json.loads(item) for item in raw]

    async def add_message(self, conversation_id: str, message: dict) -> None:
        key = self._key("conv", conversation_id, "messages")
        async with self._conn.pipeline(transaction=True) as pipe:
            pipe.rpush(key, json.dumps(message))
            pipe.ltrim(key, -self._config.max_messages, -1)
            pipe.expire(key, self._config.conversation_ttl)
            await pipe.execute()

    async def update_last_message_extras(self, conversation_id: str, extras: dict) -> bool:
        if not extras:
            return False
        key = self._key("conv", conversation_id, "messages")
        try:
            raw = await self._conn.lindex(key, -1)
            if raw is None:
                return False
            message = json.loads(raw)
            existing = message.get("additional_kwargs") or {}
            existing.update(extras)
            message["additional_kwargs"] = existing
            await self._conn.lset(key, -1, json.dumps(message))
            return True
        except Exception as exc:
            logging.warning(
                "RedisStore: update_last_message_extras failed: %s",
                exc,
                extra={"conversation_id": conversation_id},
            )
            return False

    async def get_current_agent(self, conversation_id: str) -> Optional[str]:
        return await self._conn.get(self._key("conv", conversation_id, "current_agent"))

    async def set_current_agent(self, conversation_id: str, agent_name: str) -> None:
        key = self._key("conv", conversation_id, "current_agent")
        await self._conn.set(key, agent_name, ex=self._config.conversation_ttl)

    async def get_user_info(self, conversation_id: str) -> Optional[dict]:
        raw = await self._conn.get(self._key("conv", conversation_id, "user_info"))
        return json.loads(raw) if raw else None

    async def set_user_info(self, conversation_id: str, info: dict) -> None:
        key = self._key("conv", conversation_id, "user_info")
        await self._conn.set(key, json.dumps(info), ex=self._config.conversation_ttl)

    async def get_transfer_history(self, conversation_id: str) -> list[dict]:
        raw = await self._conn.lrange(self._key("conv", conversation_id, "transfers"), 0, -1)
        return [json.loads(item) for item in raw]

    async def add_transfer(self, conversation_id: str, transfer: dict) -> None:
        key = self._key("conv", conversation_id, "transfers")
        async with self._conn.pipeline(transaction=True) as pipe:
            pipe.rpush(key, json.dumps(transfer))
            pipe.expire(key, self._config.conversation_ttl)
            await pipe.execute()

    async def get_session(self, session_id: str) -> Optional[dict]:
        raw = await self._conn.get(self._key("session", session_id))
        return json.loads(raw) if raw else None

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
        await self._conn.set(key, json.dumps(data), keepttl=True)

    async def delete_conversation(self, session_id: str) -> None:
        keys = [
            self._key("conv", session_id, "messages"),
            self._key("conv", session_id, "current_agent"),
            self._key("conv", session_id, "user_info"),
            self._key("conv", session_id, "transfers"),
            self._key("session", session_id),
        ]
        async with self._conn.pipeline(transaction=True) as pipe:
            for key in keys:
                pipe.delete(key)
            await pipe.execute()

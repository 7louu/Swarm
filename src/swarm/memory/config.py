from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class RedisStoreConfig(BaseSettings):
    redis_host: str = Field(validation_alias="SWARM_REDIS_HOST", default="localhost")
    redis_port: int = Field(validation_alias="SWARM_REDIS_PORT", default=6379)
    redis_password: str = Field(validation_alias="SWARM_REDIS_PASSWORD")

    key_prefix: str = "swarm"
    conversation_ttl: int = 86400
    session_ttl: int = 3600
    cache_ttl: int = 3600
    knowledge_ttl: int = 86400
    rag_cache_ttl: int = 3600
    max_messages: int = 50

    model_config = SettingsConfigDict(extra="ignore", env_file=".env", env_file_encoding="utf-8", populate_by_name=True)

    @field_validator("redis_port")
    @classmethod
    def validate_redis_port(cls, value):
        if not (0 < value < 65536):
            raise ValueError("Redis port must be between 1 and 65535.")
        return value

    @field_validator("redis_password")
    @classmethod
    def validate_redis_password(cls, value):
        if value.strip() == "":
            raise ValueError("Redis password cannot be empty.")
        return value

    @field_validator("key_prefix")
    @classmethod
    def validate_key_prefix(cls, value):
        if not value.strip():
            raise ValueError("Key prefix cannot be empty.")
        return value.strip().rstrip(":")

    @field_validator("conversation_ttl", "session_ttl", "cache_ttl", "knowledge_ttl", "rag_cache_ttl")
    @classmethod
    def validate_ttl(cls, value):
        if value <= 0:
            raise ValueError("TTL must be a positive integer.")
        return value

    @field_validator("max_messages")
    @classmethod
    def validate_max_messages(cls, value):
        if value <= 0:
            raise ValueError("max_messages must be a positive integer.")
        return value


@lru_cache()
def get_redis_store_config() -> RedisStoreConfig:
    return RedisStoreConfig()

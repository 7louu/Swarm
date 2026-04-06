from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from functools import lru_cache


class QdrantConfig(BaseSettings):
    host: str = Field(validation_alias="SWARM_QDRANT_HOST", default="localhost")
    port: int = Field(validation_alias="SWARM_QDRANT_PORT", default=6333)
    grpc_port: int = Field(validation_alias="SWARM_QDRANT_GRPC_PORT", default=6334)
    collection_prefix: str = "swarm_knowledge"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    chunk_size: int = 512
    chunk_overlap: int = 50

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8"
    )

    @field_validator("port", "grpc_port")
    @classmethod
    def validate_port(cls, value: int) -> int:
        if not (0 < value < 65536):
            raise ValueError("Port must be between 1 and 65535.")
        return value

    @field_validator("collection_prefix")
    @classmethod
    def validate_collection_prefix(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Collection prefix cannot be empty.")
        return value.strip()

    @field_validator("chunk_size")
    @classmethod
    def validate_chunk_size(cls, value: int) -> int:
        if value < 64:
            raise ValueError("Chunk size must be at least 64.")
        return value

    @field_validator("chunk_overlap")
    @classmethod
    def validate_chunk_overlap(cls, value: int) -> int:
        if value < 0:
            raise ValueError("Chunk overlap cannot be negative.")
        return value

    def collection_name(self, domain: str) -> str:
        return f"{self.collection_prefix}_{domain}"


@lru_cache()
def get_qdrant_config() -> QdrantConfig:
    return QdrantConfig()

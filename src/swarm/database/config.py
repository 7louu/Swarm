from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from functools import lru_cache

class DatabaseConfig(BaseSettings):
    database_url: str = Field(validation_alias="SWARM_DATABASE_URL")
    encryption_key: str = Field(validation_alias="SWARM_DB_ENCRYPTION_KEY")
    pool_size: int = 5
    max_overflow: int = 10
    echo_sql: bool = False

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8"
    )

    @field_validator("encryption_key")
    @classmethod
    def validate_encryption_key(cls, value):
        if len(value) != 64:
            raise ValueError("Encryption key must be 64 characters long.")
        return value

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value):
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError("Database URL must start with 'postgresql+asyncpg://'.")
        return value


@lru_cache()
def get_config() -> DatabaseConfig:
    return DatabaseConfig()
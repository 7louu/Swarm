from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from functools import lru_cache

class ChatwootConfig(BaseSettings):
    base_url: str = Field(validation_alias="SWARM_CHATWOOT_BASE_URL")
    api_key: str = Field(validation_alias="SWARM_CHATWOOT_API_KEY")
    account_id: int = Field(validation_alias="SWARM_CHATWOOT_ACCOUNT_ID")

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8"
    )

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value):
        if not value.startswith("http://") and not value.startswith("https://"):
            raise ValueError("Chatwoot base URL must start with 'http://' or 'https://'.")
        return value.rstrip("/")

    @field_validator("api_key")
    @classmethod
    def validate_api_key(cls, value):
        if not value.strip():
            raise ValueError("Chatwoot API key cannot be empty.")
        return value

    @field_validator("account_id")
    @classmethod
    def validate_account_id(cls, value):
        if value <= 0:
            raise ValueError("Chatwoot account ID must be a positive integer.")
        return value

@lru_cache()
def get_chatwoot_config() -> ChatwootConfig:
    return ChatwootConfig()

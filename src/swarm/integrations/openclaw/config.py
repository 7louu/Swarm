from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from functools import lru_cache


class OpenClawConfig(BaseSettings):
    webhook_url: str = Field(validation_alias="SWARM_OPENCLAW_WEBHOOK_URL")
    webhook_token: str = Field(validation_alias="SWARM_OPENCLAW_WEBHOOK_TOKEN")
    telegram_chat_id: str = Field(validation_alias="SWARM_OPENCLAW_TELEGRAM_CHAT_ID")

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8"
    )

    @field_validator("webhook_token")
    @classmethod
    def validate_webhook_token(cls, value):
        if not value.strip():
            raise ValueError("OpenClaw webhook token cannot be empty.")
        return value

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_url(cls, value):
        if not value.startswith("http://") and not value.startswith("https://"):
            raise ValueError("OpenClaw webhook URL must start with http:// or https://.")
        return value.rstrip("/")


@lru_cache()
def get_openclaw_config() -> OpenClawConfig:
    return OpenClawConfig()

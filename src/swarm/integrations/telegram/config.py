from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class TelegramConfig(BaseSettings):
    bot_token: str = Field(validation_alias="SWARM_TELEGRAM_BOT_TOKEN")
    chat_id: str = Field(validation_alias="SWARM_TELEGRAM_CHAT_ID")
    webhook_secret: str = Field(validation_alias="SWARM_TELEGRAM_WEBHOOK_SECRET")
    webhook_url: str = Field(validation_alias="SWARM_TELEGRAM_WEBHOOK_URL")
    auto_register_webhook: bool = Field(
        default=False,
        validation_alias="SWARM_TELEGRAM_AUTO_REGISTER_WEBHOOK",
    )

    model_config = SettingsConfigDict(extra="ignore", env_file=".env", env_file_encoding="utf-8", populate_by_name=True)

    @field_validator("bot_token")
    @classmethod
    def validate_bot_token(cls, value):
        if not value.strip():
            raise ValueError("Telegram bot token cannot be empty.")
        return value

    @field_validator("webhook_secret")
    @classmethod
    def validate_webhook_secret(cls, value):
        if not value.strip():
            raise ValueError("Telegram webhook secret cannot be empty.")
        return value

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_url(cls, value):
        if not value.startswith("https://"):
            raise ValueError("Telegram webhook URL must start with https://.")
        return value.rstrip("/")


REJECTION_REASONS = [
    "Too formal",
    "Too casual",
    "Off topic",
    "Too long",
]

REDIS_CUSTOM_REJECT_PREFIX = "telegram_custom_reject"
REDIS_CUSTOM_REJECT_TTL = 300


@lru_cache()
def get_telegram_config() -> TelegramConfig:
    return TelegramConfig()

"""Email integration configuration.

All SMTP fields are optional. If any required SMTP field is unset, the
EmailService falls back to console mode (logs the verification URL) so dev
environments without an SMTP server still work end-to-end.
"""

from functools import lru_cache
from typing import Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class EmailConfig(BaseSettings):
    smtp_host: Optional[str] = Field(default=None, validation_alias="SWARM_SMTP_HOST")
    smtp_port: int = Field(default=587, validation_alias="SWARM_SMTP_PORT")
    smtp_username: Optional[str] = Field(default=None, validation_alias="SWARM_SMTP_USERNAME")
    smtp_password: Optional[str] = Field(default=None, validation_alias="SWARM_SMTP_PASSWORD")
    smtp_use_tls: bool = Field(default=True, validation_alias="SWARM_SMTP_USE_TLS")
    from_address: str = Field(default="no-reply@swarm.local", validation_alias="SWARM_EMAIL_FROM_ADDRESS")
    from_name: str = Field(default="Swarm", validation_alias="SWARM_EMAIL_FROM_NAME")

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
    )

    @field_validator("smtp_host", "smtp_username", "smtp_password", mode="before")
    @classmethod
    def _empty_string_to_none(cls, value):
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator("smtp_port", mode="before")
    @classmethod
    def _empty_port_to_default(cls, value):
        if isinstance(value, str) and value.strip() == "":
            return 587
        return value

    @field_validator("smtp_use_tls", mode="before")
    @classmethod
    def _empty_tls_to_default(cls, value):
        if isinstance(value, str) and value.strip() == "":
            return True
        return value

    @field_validator("from_address", mode="before")
    @classmethod
    def _empty_from_address(cls, value):
        if isinstance(value, str) and value.strip() == "":
            return "no-reply@swarm.local"
        return value

    @field_validator("from_name", mode="before")
    @classmethod
    def _empty_from_name(cls, value):
        if isinstance(value, str) and value.strip() == "":
            return "Swarm"
        return value

    @property
    def is_smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_username and self.smtp_password)


@lru_cache()
def get_email_config() -> EmailConfig:
    return EmailConfig()

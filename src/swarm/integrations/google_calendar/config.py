from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class GoogleCalendarConfig(BaseSettings):
    client_id: str = Field(validation_alias="SWARM_GOOGLE_CALENDAR_CLIENT_ID")
    client_secret: str = Field(validation_alias="SWARM_GOOGLE_CALENDAR_CLIENT_SECRET")
    redirect_uri: str = Field(validation_alias="SWARM_GOOGLE_CALENDAR_REDIRECT_URI")

    model_config = SettingsConfigDict(extra="ignore", env_file=".env", env_file_encoding="utf-8", populate_by_name=True)

    @field_validator("client_secret")
    @classmethod
    def validate_client_secret(cls, value):
        if not value.strip():
            raise ValueError("Google Calendar client secret cannot be empty.")
        return value

    @field_validator("redirect_uri")
    @classmethod
    def validate_redirect_uri(cls, value):
        if not value.startswith("https://") and not value.startswith("http://localhost"):
            raise ValueError("Redirect URI must start with 'https://' or 'http://localhost'.")
        return value


@lru_cache()
def get_google_calendar_config() -> GoogleCalendarConfig:
    return GoogleCalendarConfig()

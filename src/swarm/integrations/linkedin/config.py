from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from functools import lru_cache

class LinkedinConfig(BaseSettings):
    client_id: str = Field(validation_alias="SWARM_LINKEDIN_CLIENT_ID")
    client_secret: str = Field(validation_alias="SWARM_LINKEDIN_CLIENT_SECRET")
    redirect_uri: str = Field(validation_alias="SWARM_LINKEDIN_REDIRECT_URI")

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8"
    )

    @field_validator("client_secret")
    @classmethod
    def validate_client_secret(cls, value):
        if not value.strip() or value == "":
            raise ValueError("LinkedIn client secret cannot be empty.")
        return value

    @field_validator("redirect_uri")
    @classmethod
    def validate_redirect_uri(cls, value):
        if not value.startswith("https://") and not value.startswith("http://localhost"):
            raise ValueError("Redirect URI must start with 'http://' or 'https://'.")
        return value

@lru_cache()
def get_linkedin_config() -> LinkedinConfig:
    return LinkedinConfig()
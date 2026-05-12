from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthConfig(BaseSettings):
    jwt_secret_key: str = Field(validation_alias="SWARM_JWT_SECRET_KEY")
    jwt_algorithm: str = Field(validation_alias="SWARM_JWT_ALGORITHM", default="HS256")
    access_token_expire_minutes: int = Field(
        validation_alias="SWARM_JWT_ACCESS_TOKEN_EXPIRE_MINUTES",
        default=15,
    )
    refresh_token_expire_days: int = Field(
        validation_alias="SWARM_JWT_REFRESH_TOKEN_EXPIRE_DAYS",
        default=14,
    )
    cookie_name: str = Field(validation_alias="SWARM_AUTH_COOKIE_NAME")
    refresh_cookie_name: str = Field(
        validation_alias="SWARM_AUTH_REFRESH_COOKIE_NAME",
        default="swarm_refresh",
    )
    cookie_secure: bool = Field(validation_alias="SWARM_AUTH_COOKIE_SECURE")
    cookie_samesite: str = Field(validation_alias="SWARM_AUTH_COOKIE_SAMESITE")
    cookie_domain: str | None = Field(default=None, validation_alias="SWARM_AUTH_COOKIE_DOMAIN")
    require_email_verification: bool = Field(default=False, validation_alias="SWARM_AUTH_REQUIRE_EMAIL_VERIFICATION")

    model_config = SettingsConfigDict(
        extra="ignore", env_file=".env", env_file_encoding="utf-8", populate_by_name=True, env_ignore_empty=True
    )

    @field_validator("cookie_samesite")
    @classmethod
    def validate_cookie_samesite(cls, value: str) -> str:
        allowed = {"lax", "strict", "none"}
        normalized = value.lower()
        if normalized not in allowed:
            raise ValueError(f"cookie_samesite must be one of {allowed}")
        return normalized

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret_key(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("JWT secret key must be at least 32 characters long.")
        return value

    @field_validator("access_token_expire_minutes")
    @classmethod
    def validate_access_token_expire_minutes(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Access token expiration must be a positive integer.")
        return value

    @field_validator("refresh_token_expire_days")
    @classmethod
    def validate_refresh_token_expire_days(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("Refresh token expiration must be a positive integer.")
        return value


@lru_cache()
def get_auth_config() -> AuthConfig:
    return AuthConfig()

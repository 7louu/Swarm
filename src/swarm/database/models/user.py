import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import text
from sqlmodel import Field, SQLModel


class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"
    PLATFORM_ADMIN = "platform_admin"


class PrimaryUseCase(str, Enum):
    SUPPORT = "support"
    SALES = "sales"
    PROJECT_MANAGEMENT = "project_management"
    MARKETING = "marketing"
    ALL = "all"


class AuthProvider(str, Enum):
    LOCAL = "local"
    GOOGLE = "google"


class User(SQLModel, table=True):
    __tablename__ = "user_account"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    email: str = Field(unique=True, index=True)
    password_hash: Optional[str] = Field(default=None)
    display_name: Optional[str] = None
    role: UserRole = Field(default=UserRole.USER, index=True)
    is_active: bool = Field(default=True)

    avatar_seed: str = Field(default="")
    avatar_style: str = Field(default="avataaars")
    primary_use_case: Optional[PrimaryUseCase] = Field(default=None)
    onboarding_completed: bool = Field(default=False)
    onboarding_version: int = Field(default=1)

    auth_provider: AuthProvider = Field(default=AuthProvider.LOCAL)
    google_linked: bool = Field(default=False)
    email_verified: bool = Field(default=False)
    last_seen_at: Optional[datetime] = Field(default=None)
    deleted_at: Optional[datetime] = Field(default=None, index=True)

    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

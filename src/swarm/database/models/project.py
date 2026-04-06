from sqlmodel import SQLModel, Field
from sqlalchemy import text
from enum import Enum
from datetime import datetime, UTC
from typing import Optional
import uuid


class ProjectStatus(str, Enum):
    ACTIVE = "active"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class Project(SQLModel, table=True):
    __tablename__ = "project"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str
    description: Optional[str] = None
    status: ProjectStatus = ProjectStatus.ACTIVE
    created_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()")
        }
    )
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(UTC).replace(tzinfo=None)
        }
    )

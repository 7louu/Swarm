import uuid
from datetime import datetime, time, timezone

from sqlalchemy import Column, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class PostingSchedule(SQLModel, table=True):
    __tablename__ = "posting_schedule"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    platform: str
    days: list[str] = Field(sa_column=Column(JSONB, default=list))
    post_time: time
    timezone: str
    max_posts_per_day: int = 1
    max_posts_per_week: int = 3
    is_active: bool = True
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

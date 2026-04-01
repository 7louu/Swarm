from sqlmodel import SQLModel, Field
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import Column, text
from datetime import datetime, time, UTC
import uuid
class PostingSchedule(SQLModel, table=True):
    __tablename__= "posting_schedule"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    platform: str
    days: list[str] = Field(
        sa_column=Column(
            JSONB,
            default=list
        )
    )
    post_time: time
    timezone: str
    max_posts_per_day: int = 1
    max_posts_per_week: int = 3
    is_active: bool = True
    created_at: datetime = Field(
        sa_column_kwargs = {
            "server_default": text("NOW()")
        }
    )
    updated_at: datetime = Field(
        sa_column_kwargs = {
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(UTC).replace(tzinfo=None)
        }
    )
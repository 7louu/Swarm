import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import Column, ForeignKey, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class ScheduleFrequency(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"


class UserSchedule(SQLModel, table=True):
    __tablename__ = "user_schedule"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(
        sa_column=Column(
            ForeignKey("user_account.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    label: str
    frequency: ScheduleFrequency = Field(
        default=ScheduleFrequency.DAILY,
        sa_column=Column(
            SAEnum(
                ScheduleFrequency,
                name="schedulefrequency",
                values_callable=lambda enum_cls: [e.value for e in enum_cls],
            ),
            nullable=False,
        ),
    )
    hour: int = Field(default=9, ge=0, le=23)
    day_of_week: Optional[int] = Field(default=None, ge=0, le=6)
    action: str = Field(default="content_generation")
    payload: dict = Field(
        default_factory=dict, sa_column=Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    )
    enabled: bool = Field(default=True)
    last_run_at: Optional[datetime] = Field(default=None, sa_column_kwargs={"nullable": True})
    next_run_at: datetime
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

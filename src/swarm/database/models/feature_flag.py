from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import text
from sqlmodel import Field, SQLModel


class FeatureFlag(SQLModel, table=True):
    __tablename__ = "feature_flag"

    key: str = Field(primary_key=True, max_length=100)
    enabled: bool = Field(default=True)
    description: Optional[str] = Field(default=None)

    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

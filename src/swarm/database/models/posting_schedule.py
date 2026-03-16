from sqlmodel import Field, SQLModel
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import column
from datetime import datetime
import uuid
class PostingSchedule(SQLModel, table=True):
    __tablename__= "posting_schedule"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    platform: str
    days: list[str] = Field(
        default_factory=list,
        sa_column=column(
            JSONB,
            default=[]
        )
    )
    post_time: datetime
    timezone: str
    max_posts_per_day: int = 1
    max_posts_per_week: int = 3
    is_active: bool = True
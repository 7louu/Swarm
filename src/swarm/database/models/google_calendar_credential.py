import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, ForeignKey, Unicode, UniqueConstraint, text
from sqlalchemy_utils import StringEncryptedType
from sqlalchemy_utils.types.encrypted.encrypted_type import AesEngine
from sqlmodel import Field, SQLModel

from swarm.database.config import get_config

config = get_config()


class GoogleCalendarCredential(SQLModel, table=True):
    __tablename__ = "google_calendar_credential"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "google_account_id",
            name="uq_google_calendar_credential_user_account",
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(
        sa_column=Column(
            ForeignKey("user_account.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    access_token: str = Field(sa_column=Column(StringEncryptedType(Unicode, config.encryption_key, AesEngine, "pkcs5")))
    refresh_token: Optional[str] = Field(
        sa_column=Column(
            StringEncryptedType(Unicode, config.encryption_key, AesEngine, "pkcs5"),
            nullable=True,
        )
    )
    token_expires_at: datetime
    google_account_id: str
    google_email: str
    is_active: bool = True
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

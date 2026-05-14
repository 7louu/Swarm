import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, ForeignKey, Unicode, UniqueConstraint, text
from sqlalchemy_utils import StringEncryptedType
from sqlalchemy_utils.types.encrypted.encrypted_type import AesEngine
from sqlmodel import Field, SQLModel

from swarm.database.config import get_config

config = get_config()


class LinkedinCredential(SQLModel, table=True):
    __tablename__ = "linkedin_credential"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "linkedin_user_id",
            name="uq_linkedin_credential_user_linkedin_user",
        ),
    )
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    # Per-user LinkedIn connection. Each Swarm user owns their own credential
    # row; workers/tools look up the credential by the artifact's owner_id.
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
    linkedin_user_id: str
    linkedin_username: str
    is_active: bool = True
    created_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    updated_at: datetime = Field(
        sa_column_kwargs={
            "server_default": text("NOW()"),
            "onupdate": lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        }
    )

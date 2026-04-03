from sqlmodel import SQLModel, Field
from sqlalchemy_utils import EncryptedType
from sqlalchemy_utils.types.encrypted.encrypted_type import AesEngine
from sqlalchemy import Column, Unicode, text
from datetime import UTC, datetime
from typing import Optional
from swarm.database.config import get_config
import uuid

config = get_config()

class LinkedinCredential(SQLModel, table=True):
    __tablename__= "linkedin_credential"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    access_token: str = Field(
        sa_column=Column(
            EncryptedType(
                Unicode,
                config.encryption_key,
                AesEngine,
                'pkcs5'
            )
        )
    )
    refresh_token: Optional[str] = Field(
        sa_column=Column(
            EncryptedType(
                Unicode,
                config.encryption_key,
                AesEngine,
                'pkcs5'
            ),
            nullable=True
        )
    )
    token_expires_at: datetime
    linkedin_user_id: str = Field(unique=True)
    linkedin_username: str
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
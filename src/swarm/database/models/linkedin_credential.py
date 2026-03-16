from sqlmodel import Field, SQLModel
from sqlalchemy_utils import EncryptedType
from sqlalchemy_utils.types.encrypted.encrypted_type import AesEngine
from sqlalchemy import column, Unicode
from datetime import datetime
from typing import Optional
import uuid
import os

class LinkedinCredential(SQLModel, table=True):
    __tablename__= "linkedin_credential"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    access_token: str = Field(
        sa_column=column(
            EncryptedType(
                Unicode,
                os.getenv("SWARM_DB_ENCRYPTION_KEY"),
                AesEngine,
                'pkcs5'
            )
        )
    )
    refresh_token: Optional[str] = Field(
        sa_column=column(
            EncryptedType(
                Unicode,
                os.getenv("SWARM_DB_ENCRYPTION_KEY"),
                AesEngine,
                'pkcs5'
            )
        )
    )
    token_expires_at: datetime
    linkedin_user_id: str
    linkedin_username: str
    is_active: bool = True
    created_at: datetime
    updated_at: datetime
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import text
from sqlmodel import Field, SQLModel


class RefreshToken(SQLModel, table=True):
    __tablename__ = "refresh_token"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="user_account.id", index=True)
    token_hash: str = Field(unique=True, index=True)
    issued_at: datetime = Field(sa_column_kwargs={"server_default": text("NOW()")})
    expires_at: datetime
    revoked_at: Optional[datetime] = Field(default=None)
    replaced_by_id: Optional[uuid.UUID] = Field(default=None, foreign_key="refresh_token.id")
    user_agent: Optional[str] = Field(default=None)
    ip_address: Optional[str] = Field(default=None)

    @property
    def is_active(self) -> bool:
        if self.revoked_at is not None:
            return False
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        return self.expires_at > now

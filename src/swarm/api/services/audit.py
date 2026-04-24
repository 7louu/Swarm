from __future__ import annotations

import logging
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.models.audit_log import AuditLog
from swarm.database.models.user import User

logger = logging.getLogger(__name__)


async def record_audit(
    session: AsyncSession,
    *,
    actor: Optional[User],
    action: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[UUID] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> Optional[AuditLog]:
    try:
        row = AuditLog(
            actor_id=actor.id if actor is not None else None,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            audit_metadata=metadata or {},
        )
        session.add(row)
        await session.flush()
        return row
    except Exception as exc:
        logger.warning(
            "record_audit failed: action=%s entity=%s/%s err=%s",
            action,
            entity_type,
            entity_id,
            exc,
        )
        return None

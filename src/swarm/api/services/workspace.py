from __future__ import annotations

import uuid
from typing import Any, Optional

from sqlalchemy import Select, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.models.workspace_common import OwnerSummary
from swarm.database.models.user import User, UserRole

MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 20


def clamp_pagination(page: int, page_size: int) -> tuple[int, int]:
    """Return a (page, page_size) tuple bounded to safe values."""
    page = max(1, page)
    page_size = max(1, min(MAX_PAGE_SIZE, page_size))
    return page, page_size


def apply_text_search(stmt: Select, q: Optional[str], columns: list[Any]) -> Select:
    """Apply Postgres full-text search over `columns` for query string `q`.

    Uses `websearch_to_tsquery('english', :q)` so users can type natural
    phrases with quotes, OR, and `-` exclusions. Columns are coalesced so
    nullable fields (description, company, etc.) do not break the tsvector
    build.
    """
    if not q or not q.strip():
        return stmt
    parts = [func.coalesce(col, "") for col in columns]
    # Concatenate with a separator so adjacent tokens don't glue.
    combined = parts[0]
    for part in parts[1:]:
        combined = combined + " " + part
    tsv = func.to_tsvector("english", combined)
    tsq = func.websearch_to_tsquery("english", q)
    return stmt.where(tsv.op("@@")(tsq))


def apply_sort(stmt: Select, model: Any, sort: str, order: str, allowed: set[str]) -> Select:
    """Apply ORDER BY using a whitelisted column name."""
    if sort not in allowed:
        sort = "created_at"
    column = getattr(model, sort)
    return stmt.order_by(desc(column) if order == "desc" else column)


async def count_total(session: AsyncSession, stmt: Select, model: Any) -> int:
    """Count the rows matching a filtered SELECT statement.

    Strips ORDER BY / LIMIT / OFFSET before wrapping in COUNT(*).
    """
    count_stmt = select(func.count()).select_from(stmt.order_by(None).limit(None).offset(None).subquery())
    result = await session.execute(count_stmt)
    return int(result.scalar_one() or 0)


async def build_owner_map(
    session: AsyncSession,
    owner_ids: list[uuid.UUID],
    current_user: User,
) -> dict[uuid.UUID, OwnerSummary]:
    """Return {owner_id: OwnerSummary}. Non-admin callers get an empty map
    (owner enrichment is only meaningful for admin list views)."""
    if current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        return {}
    unique = list({oid for oid in owner_ids if oid is not None})
    if not unique:
        return {}
    rows = await session.execute(select(User).where(User.id.in_(unique)))
    users = rows.scalars().all()
    return {user.id: OwnerSummary.model_validate(user) for user in users}


def paginate(stmt: Select, page: int, page_size: int) -> Select:
    return stmt.limit(page_size).offset((page - 1) * page_size)

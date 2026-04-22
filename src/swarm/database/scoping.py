"""Query scoping helpers for owner-based access control."""

from typing import Any

from sqlalchemy.sql import Select

from swarm.database.models.user import User, UserRole


def scope_to_owner(stmt: Select, model: Any, user: User, *, admin_sees_all: bool = True) -> Select:
    """Restrict a SELECT statement to rows owned by `user`.

    Admins and super-admins see everything by default (`admin_sees_all=True`).
    Regular users see only rows with `owner_id == user.id`.

    The agent tool layer should pass `admin_sees_all=False` so that even admin
    users get conversation-scoped results; cross-tenant reads belong to the
    admin dashboard APIs (L16+).
    """
    if admin_sees_all and user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        return stmt
    return stmt.where(model.owner_id == user.id)

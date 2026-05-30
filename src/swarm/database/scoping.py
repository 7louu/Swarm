from typing import Any

from sqlalchemy.sql import Select

from swarm.database.models.user import User, UserRole


def scope_to_owner(stmt: Select, model: Any, user: User, *, admin_sees_all: bool = True) -> Select:
    if admin_sees_all and user.role in (UserRole.ADMIN, UserRole.PLATFORM_ADMIN):
        return stmt
    return stmt.where(model.owner_id == user.id)

import csv
import io
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import case, distinct, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import require_admin, require_platform_admin
from swarm.api.auth.email_verification import create_email_verification_token
from swarm.api.auth.google_oauth import get_google_oauth_config
from swarm.api.models.admin import (
    AdminUserActionResponse,
    AdminUserListResponse,
    AdminUserResponse,
    AdminUserUpdateRequest,
    AnalyticsOverviewResponse,
    AuditActionsResponse,
    AuditLogActor,
    AuditLogEntryResponse,
    AuditLogListResponse,
    IntegrationAdoption,
    MessagesSeriesPoint,
    MessagesSeriesResponse,
    ToolsAnalyticsResponse,
    ToolUsageRow,
)
from swarm.api.services.audit import record_audit
from swarm.database.models.audit_log import AuditLog
from swarm.database.models.hubspot_credential import HubspotCredential
from swarm.database.models.jira_credential import JiraCredential
from swarm.database.models.linkedin_credential import LinkedinCredential
from swarm.database.models.message_log import MessageLog
from swarm.database.models.tool_call_log import ToolCallLog
from swarm.database.models.user import User, UserRole
from swarm.database.session import get_session

router = APIRouter()

logger = logging.getLogger(__name__)

MAX_PAGE_SIZE = 100


def _naive_utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _base_query():
    """Users query that hides soft-deleted rows."""
    return select(User).where(User.deleted_at.is_(None))


async def _count_platform_admins(session: AsyncSession) -> int:
    result = await session.execute(
        select(func.count()).select_from(User).where(User.role == UserRole.PLATFORM_ADMIN, User.deleted_at.is_(None))
    )
    return int(result.scalar_one() or 0)


async def _load_user_or_404(session: AsyncSession, user_id: uuid.UUID) -> User:
    result = await session.execute(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    user = result.scalars().first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


async def _load_user_including_deleted_or_404(session: AsyncSession, user_id: uuid.UUID) -> User:
    """Load a user regardless of soft-delete state. Used by restore."""
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.get("/admin/users", response_model=AdminUserListResponse)
async def list_users(
    q: Optional[str] = Query(default=None, max_length=120),
    role: Optional[UserRole] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    email_verified: Optional[bool] = Query(default=None),
    include_deleted: bool = Query(default=False),
    deleted_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=MAX_PAGE_SIZE),
    sort: str = Query(default="created_at"),
    order: str = Query(default="desc", pattern="^(asc|desc)$"),
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> AdminUserListResponse:
    filters = []
    if deleted_only:
        filters.append(User.deleted_at.is_not(None))
    elif not include_deleted:
        filters.append(User.deleted_at.is_(None))
    if q:
        pattern = f"%{q.lower()}%"
        filters.append(
            or_(
                func.lower(User.email).like(pattern),
                func.lower(func.coalesce(User.display_name, "")).like(pattern),
            )
        )
    if role is not None:
        filters.append(User.role == role)
    if is_active is not None:
        filters.append(User.is_active.is_(is_active))
    if email_verified is not None:
        filters.append(User.email_verified.is_(email_verified))

    sortable = {
        "created_at": User.created_at,
        "email": User.email,
        "last_seen_at": User.last_seen_at,
        "role": User.role,
    }
    sort_col = sortable.get(sort, User.created_at)
    direction = sort_col.asc() if order == "asc" else sort_col.desc()

    count_stmt = select(func.count()).select_from(User).where(*filters)
    total = int((await session.execute(count_stmt)).scalar_one() or 0)

    offset = (page - 1) * page_size
    list_stmt = select(User).where(*filters).order_by(direction, User.id.desc()).offset(offset).limit(page_size)
    rows = (await session.execute(list_stmt)).scalars().all()

    return AdminUserListResponse(
        items=[AdminUserResponse.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        has_more=offset + len(rows) < total,
    )


@router.get("/admin/users.csv")
async def export_users_csv(
    q: Optional[str] = Query(default=None, max_length=120),
    role: Optional[UserRole] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    include_deleted: bool = Query(default=False),
    deleted_only: bool = Query(default=False),
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> StreamingResponse:
    filters = []
    if deleted_only:
        filters.append(User.deleted_at.is_not(None))
    elif not include_deleted:
        filters.append(User.deleted_at.is_(None))
    if q:
        pattern = f"%{q.lower()}%"
        filters.append(
            or_(
                func.lower(User.email).like(pattern),
                func.lower(func.coalesce(User.display_name, "")).like(pattern),
            )
        )
    if role is not None:
        filters.append(User.role == role)
    if is_active is not None:
        filters.append(User.is_active.is_(is_active))

    stmt = select(User).where(*filters).order_by(User.created_at.desc())
    rows = (await session.execute(stmt)).scalars().all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "email",
            "display_name",
            "role",
            "is_active",
            "email_verified",
            "auth_provider",
            "last_seen_at",
            "created_at",
        ]
    )
    for user in rows:
        writer.writerow(
            [
                str(user.id),
                user.email,
                user.display_name or "",
                user.role.value,
                "true" if user.is_active else "false",
                "true" if user.email_verified else "false",
                user.auth_provider.value,
                user.last_seen_at.isoformat() if user.last_seen_at else "",
                user.created_at.isoformat() if user.created_at else "",
            ]
        )

    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="users.csv"'},
    )


@router.patch("/admin/users/{user_id}", response_model=AdminUserResponse)
async def update_user(
    user_id: uuid.UUID,
    body: AdminUserUpdateRequest,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_admin),
) -> AdminUserResponse:
    if body.role is None and body.is_active is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No fields to update",
        )

    user = await _load_user_or_404(session, user_id)

    # --- Role change: platform_admin-only, with self-demote guard.
    if body.role is not None and body.role != user.role:
        if current_user.role != UserRole.PLATFORM_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only platform admins can change roles",
            )
        if user.id == current_user.id and body.role != UserRole.PLATFORM_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot demote yourself",
            )
        if (
            user.role == UserRole.PLATFORM_ADMIN
            and body.role != UserRole.PLATFORM_ADMIN
            and await _count_platform_admins(session) <= 1
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot demote the last platform admin",
            )

        previous_role = user.role
        user.role = body.role
        session.add(user)
        await record_audit(
            session,
            actor=current_user,
            action="user.role_change",
            entity_type="user",
            entity_id=user.id,
            metadata={"from": previous_role.value, "to": body.role.value},
        )

    # --- Activation toggle: admin+, with self-deactivate guard.
    if body.is_active is not None and body.is_active != user.is_active:
        if user.id == current_user.id and body.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate yourself",
            )
        if (
            user.role == UserRole.PLATFORM_ADMIN
            and body.is_active is False
            and await _count_platform_admins(session) <= 1
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot deactivate the last platform admin",
            )

        user.is_active = body.is_active
        session.add(user)
        await record_audit(
            session,
            actor=current_user,
            action="user.reactivate" if body.is_active else "user.deactivate",
            entity_type="user",
            entity_id=user.id,
            metadata={"email": user.email},
        )

    await session.commit()
    await session.refresh(user)
    return AdminUserResponse.model_validate(user)


@router.post(
    "/admin/users/{user_id}/resend-verification",
    response_model=AdminUserActionResponse,
)
async def admin_resend_verification(
    user_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_admin),
) -> AdminUserActionResponse:
    user = await _load_user_or_404(session, user_id)

    if user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User email is already verified",
        )

    email_service = getattr(request.app.state, "email_service", None)
    if email_service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email service not configured",
        )

    token = create_email_verification_token(user.id)
    frontend_url = get_google_oauth_config().frontend_url.rstrip("/")
    verification_url = f"{frontend_url}/verify/{token}"
    try:
        await email_service.send_verification_email(user.email, verification_url)
    except Exception:
        logger.exception("Admin resend verification failed for user %s", user.email)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to send verification email",
        ) from None

    await record_audit(
        session,
        actor=current_user,
        action="user.resend_verification",
        entity_type="user",
        entity_id=user.id,
        metadata={"email": user.email},
    )
    await session.commit()
    return AdminUserActionResponse(status="sent")


@router.delete(
    "/admin/users/{user_id}",
    response_model=AdminUserActionResponse,
)
async def soft_delete_user(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_platform_admin),
) -> AdminUserActionResponse:
    user = await _load_user_or_404(session, user_id)

    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete yourself",
        )
    if user.role == UserRole.PLATFORM_ADMIN and await _count_platform_admins(session) <= 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete the last platform admin",
        )

    user.deleted_at = _naive_utcnow()
    user.is_active = False
    session.add(user)
    await record_audit(
        session,
        actor=current_user,
        action="user.soft_delete",
        entity_type="user",
        entity_id=user.id,
        metadata={"email": user.email, "role": user.role.value},
    )
    await session.commit()
    return AdminUserActionResponse(status="deleted")


@router.post(
    "/admin/users/{user_id}/restore",
    response_model=AdminUserResponse,
)
async def restore_user(
    user_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(require_platform_admin),
) -> AdminUserResponse:
    user = await _load_user_including_deleted_or_404(session, user_id)

    if user.deleted_at is None and user.is_active:
        # Already in normal state; nothing to do but return current row.
        return AdminUserResponse.model_validate(user)

    user.deleted_at = None
    user.is_active = True
    session.add(user)
    await record_audit(
        session,
        actor=current_user,
        action="user.restore",
        entity_type="user",
        entity_id=user.id,
        metadata={"email": user.email, "role": user.role.value},
    )
    await session.commit()
    await session.refresh(user)
    return AdminUserResponse.model_validate(user)


WINDOW_DAYS = {"7d": 7, "30d": 30, "90d": 90}


def _window_cutoff(window: str) -> datetime:
    days = WINDOW_DAYS.get(window, 7)
    return _naive_utcnow() - timedelta(days=days)


async def _scalar_count(session: AsyncSession, stmt) -> int:
    return int((await session.execute(stmt)).scalar_one() or 0)


# In-process TTL cache for analytics endpoints. The dashboards poll cheaply
# but every request runs several count/group-by queries; a 60s cache keeps
# the UI responsive without showing meaningfully stale data and acts as a
# light rate-limit (a flood of refreshes hits the DB at most once per minute).
ANALYTICS_CACHE_TTL_SECONDS = 60.0
_analytics_cache: dict[str, tuple[float, object]] = {}


def _cache_get(key: str) -> object | None:
    import time

    entry = _analytics_cache.get(key)
    if entry is None:
        return None
    expires_at, value = entry
    if time.monotonic() >= expires_at:
        _analytics_cache.pop(key, None)
        return None
    return value


def _cache_set(key: str, value: object) -> None:
    import time

    _analytics_cache[key] = (
        time.monotonic() + ANALYTICS_CACHE_TTL_SECONDS,
        value,
    )


@router.get("/admin/analytics/overview", response_model=AnalyticsOverviewResponse)
async def analytics_overview(
    request: Request,
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> AnalyticsOverviewResponse:
    cache_key = "overview"
    cached = _cache_get(cache_key)
    if isinstance(cached, AnalyticsOverviewResponse):
        return cached
    now = _naive_utcnow()
    cutoff_7d = now - timedelta(days=7)
    cutoff_30d = now - timedelta(days=30)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    users_total = await _scalar_count(
        session,
        select(func.count()).select_from(User).where(User.deleted_at.is_(None)),
    )
    new_users_7d = await _scalar_count(
        session,
        select(func.count()).select_from(User).where(User.deleted_at.is_(None)).where(User.created_at >= cutoff_7d),
    )
    dau = await _scalar_count(
        session,
        select(func.count(func.distinct(MessageLog.user_id)))
        .where(MessageLog.created_at >= today_start)
        .where(MessageLog.user_id.is_not(None)),
    )
    wau = await _scalar_count(
        session,
        select(func.count(func.distinct(MessageLog.user_id)))
        .where(MessageLog.created_at >= cutoff_7d)
        .where(MessageLog.user_id.is_not(None)),
    )
    mau = await _scalar_count(
        session,
        select(func.count(func.distinct(MessageLog.user_id)))
        .where(MessageLog.created_at >= cutoff_30d)
        .where(MessageLog.user_id.is_not(None)),
    )

    tool_total_7d = await _scalar_count(
        session,
        select(func.count()).select_from(ToolCallLog).where(ToolCallLog.created_at >= cutoff_7d),
    )
    tool_success_7d = await _scalar_count(
        session,
        select(func.count())
        .select_from(ToolCallLog)
        .where(ToolCallLog.created_at >= cutoff_7d)
        .where(ToolCallLog.success.is_(True)),
    )
    tool_error_rate = round(1.0 - (tool_success_7d / tool_total_7d), 4) if tool_total_7d > 0 else 0.0

    hubspot_users = await _scalar_count(
        session,
        select(func.count(func.distinct(HubspotCredential.user_id))).where(HubspotCredential.is_active.is_(True)),
    )
    jira_users = await _scalar_count(
        session,
        select(func.count(func.distinct(JiraCredential.user_id))).where(JiraCredential.is_active.is_(True)),
    )
    linkedin_users = await _scalar_count(
        session,
        select(func.count(func.distinct(LinkedinCredential.user_id))).where(LinkedinCredential.is_active.is_(True)),
    )

    def _pct(connected: int) -> float:
        if users_total <= 0:
            return 0.0
        return round(connected / users_total, 4)

    integration_adoption = IntegrationAdoption(
        hubspot_pct=_pct(hubspot_users),
        jira_pct=_pct(jira_users),
        linkedin_pct=_pct(linkedin_users),
    )

    redis_store = getattr(request.app.state, "redis_store", None)
    active_sessions = 0
    if redis_store is not None:
        try:
            active_sessions = int(await redis_store.count_active_sessions())
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to count active sessions: %s", exc)

    response = AnalyticsOverviewResponse(
        users_total=users_total,
        new_users_7d=new_users_7d,
        dau=dau,
        wau=wau,
        mau=mau,
        active_sessions=active_sessions,
        tool_error_rate=tool_error_rate,
        integration_adoption=integration_adoption,
    )
    _cache_set(cache_key, response)
    return response


@router.get("/admin/analytics/messages", response_model=MessagesSeriesResponse)
async def analytics_messages(
    window: str = Query(default="7d", pattern="^(7d|30d|90d)$"),
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> MessagesSeriesResponse:
    cache_key = f"messages:{window}"
    cached = _cache_get(cache_key)
    if isinstance(cached, MessagesSeriesResponse):
        return cached
    cutoff = _window_cutoff(window)
    day_col = func.date(MessageLog.created_at).label("day")

    # Average latency is sourced from ToolCallLog grouped by day
    # for turn latency (we do not currently log per-turn latency on
    # MessageLog itself). The number is informational only.
    stmt = (
        select(day_col, MessageLog.agent, func.count().label("count"))
        .where(MessageLog.created_at >= cutoff)
        .group_by(day_col, MessageLog.agent)
        .order_by(day_col.asc(), MessageLog.agent.asc())
    )
    rows = (await session.execute(stmt)).all()

    latency_stmt = (
        select(
            func.date(ToolCallLog.created_at).label("day"),
            func.coalesce(func.avg(ToolCallLog.latency_ms), 0).label("avg_latency"),
        )
        .where(ToolCallLog.created_at >= cutoff)
        .group_by(func.date(ToolCallLog.created_at))
    )
    latency_rows = (await session.execute(latency_stmt)).all()
    latency_by_day: dict[str, int] = {}
    for row in latency_rows:
        day_key = row.day.isoformat() if hasattr(row.day, "isoformat") else str(row.day)
        latency_by_day[day_key] = int(row.avg_latency or 0)

    points: list[MessagesSeriesPoint] = []
    for row in rows:
        day_str = row.day.isoformat() if hasattr(row.day, "isoformat") else str(row.day)
        points.append(
            MessagesSeriesPoint(
                day=day_str,
                agent=row.agent,
                count=int(row.count),
                avg_latency_ms=latency_by_day.get(day_str, 0),
            )
        )
    agents = sorted({p.agent for p in points})
    total_turns = sum(p.count for p in points)
    response = MessagesSeriesResponse(
        window=window,
        agents=agents,
        points=points,
        total_turns=total_turns,
    )
    _cache_set(cache_key, response)
    return response


@router.get("/admin/analytics/tools", response_model=ToolsAnalyticsResponse)
async def analytics_tools(
    window: str = Query(default="7d", pattern="^(7d|30d|90d)$"),
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_admin),
) -> ToolsAnalyticsResponse:
    cache_key = f"tools:{window}"
    cached = _cache_get(cache_key)
    if isinstance(cached, ToolsAnalyticsResponse):
        return cached
    cutoff = _window_cutoff(window)
    success_sum = func.sum(case((ToolCallLog.success.is_(True), 1), else_=0)).label("success")

    stmt = (
        select(
            ToolCallLog.tool_name.label("tool_name"),
            func.count().label("total"),
            success_sum,
            func.coalesce(func.avg(ToolCallLog.latency_ms), 0).label("avg_latency"),
        )
        .where(ToolCallLog.created_at >= cutoff)
        .group_by(ToolCallLog.tool_name)
        .order_by(func.count().desc())
    )
    rows = (await session.execute(stmt)).all()

    tools: list[ToolUsageRow] = []
    for row in rows:
        total = int(row.total or 0)
        success = int(row.success or 0)
        rate = (success / total) if total > 0 else 0.0
        tools.append(
            ToolUsageRow(
                tool_name=row.tool_name,
                total=total,
                success=success,
                failure=total - success,
                success_rate=round(rate, 4),
                avg_latency_ms=int(row.avg_latency or 0),
            )
        )
    response = ToolsAnalyticsResponse(window=window, tools=tools)
    _cache_set(cache_key, response)
    return response


@router.get(
    "/platform/audit-log",
    response_model=AuditLogListResponse,
)
async def list_audit_log(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
    action: Optional[str] = Query(default=None),
    entity_type: Optional[str] = Query(default=None),
    actor_id: Optional[uuid.UUID] = Query(default=None),
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_platform_admin),
) -> AuditLogListResponse:
    filters = []
    if action:
        filters.append(AuditLog.action == action)
    if entity_type:
        filters.append(AuditLog.entity_type == entity_type)
    if actor_id is not None:
        filters.append(AuditLog.actor_id == actor_id)

    count_stmt = select(func.count()).select_from(AuditLog)
    for f in filters:
        count_stmt = count_stmt.where(f)
    total = int((await session.execute(count_stmt)).scalar_one() or 0)

    offset = (page - 1) * page_size
    stmt = select(AuditLog, User).join(User, User.id == AuditLog.actor_id, isouter=True)
    for f in filters:
        stmt = stmt.where(f)
    stmt = stmt.order_by(AuditLog.created_at.desc()).offset(offset).limit(page_size)

    rows = (await session.execute(stmt)).all()
    items: list[AuditLogEntryResponse] = []
    for entry, actor in rows:
        actor_payload = AuditLogActor.model_validate(actor) if actor is not None else None
        items.append(
            AuditLogEntryResponse(
                id=entry.id,
                action=entry.action,
                entity_type=entry.entity_type,
                entity_id=entry.entity_id,
                metadata=entry.audit_metadata or {},
                created_at=entry.created_at,
                actor=actor_payload,
            )
        )

    return AuditLogListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_more=(offset + len(items)) < total,
    )


@router.get(
    "/platform/audit-log/actions",
    response_model=AuditActionsResponse,
)
async def list_audit_log_actions(
    session: AsyncSession = Depends(get_session),
    _current_user: User = Depends(require_platform_admin),
) -> AuditActionsResponse:
    cache_key = "audit:actions"
    cached = _cache_get(cache_key)
    if isinstance(cached, AuditActionsResponse):
        return cached

    stmt = select(distinct(AuditLog.action)).order_by(AuditLog.action.asc())
    rows = (await session.execute(stmt)).all()
    actions = [row[0] for row in rows if row[0]]
    response = AuditActionsResponse(actions=actions)
    _cache_set(cache_key, response)
    return response

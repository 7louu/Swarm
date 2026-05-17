import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.api.auth.dependencies import get_current_user
from swarm.api.models.automation import (
    NotificationListResponse,
    NotificationResponse,
    ScheduleCreate,
    ScheduleListResponse,
    ScheduleResponse,
    ScheduleUpdate,
    TriggerCreate,
    TriggerListResponse,
    TriggerResponse,
    TriggerUpdate,
    WebhookFireResponse,
)
from swarm.api.services.automation import compute_next_run, trigger_action
from swarm.database.models.notification import Notification
from swarm.database.models.user import User
from swarm.database.models.user_schedule import UserSchedule
from swarm.database.models.user_webhook_token import UserWebhookToken
from swarm.database.session import get_session

router = APIRouter()


@router.get("/automation/triggers", response_model=TriggerListResponse)
async def list_triggers(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TriggerListResponse:
    stmt = (
        select(UserWebhookToken)
        .where(UserWebhookToken.user_id == current_user.id)
        .order_by(desc(UserWebhookToken.created_at))
    )
    result = await session.execute(stmt)
    rows = list(result.scalars().all())
    return TriggerListResponse(items=[TriggerResponse.model_validate(r) for r in rows])


@router.post("/automation/triggers", response_model=TriggerResponse, status_code=201)
async def create_trigger(
    payload: TriggerCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TriggerResponse:
    trigger = UserWebhookToken(
        user_id=current_user.id,
        label=payload.label,
        action=payload.action,
        payload_template=payload.payload_template,
    )
    session.add(trigger)
    await session.commit()
    await session.refresh(trigger)
    return TriggerResponse.model_validate(trigger)


@router.patch("/automation/triggers/{trigger_id}", response_model=TriggerResponse)
async def update_trigger(
    trigger_id: uuid.UUID,
    payload: TriggerUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> TriggerResponse:
    result = await session.execute(
        select(UserWebhookToken).where(
            UserWebhookToken.id == trigger_id,
            UserWebhookToken.user_id == current_user.id,
        )
    )
    trigger = result.scalars().first()
    if trigger is None:
        raise HTTPException(status_code=404, detail="Trigger not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(trigger, key, value)
    await session.commit()
    await session.refresh(trigger)
    return TriggerResponse.model_validate(trigger)


@router.delete("/automation/triggers/{trigger_id}", status_code=204)
async def delete_trigger(
    trigger_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    result = await session.execute(
        select(UserWebhookToken).where(
            UserWebhookToken.id == trigger_id,
            UserWebhookToken.user_id == current_user.id,
        )
    )
    trigger = result.scalars().first()
    if trigger is None:
        raise HTTPException(status_code=404, detail="Trigger not found")
    await session.delete(trigger)
    await session.commit()


@router.post("/webhook/{slug}", response_model=WebhookFireResponse)
async def fire_webhook(
    slug: str,
    request: Request,
    session: AsyncSession = Depends(get_session),
    body: dict = Body(default_factory=dict),
) -> WebhookFireResponse:
    redis_pool = request.app.state.redis_pool
    rate_key = f"webhook:rate:{slug}"
    try:
        count = await redis_pool.incr(rate_key)
        if count == 1:
            await redis_pool.expire(rate_key, 60)
    except Exception:
        logging.exception("Failed to increment webhook rate counter")
        count = 0
    if count and count > 10:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    result = await session.execute(select(UserWebhookToken).where(UserWebhookToken.slug == slug))
    trigger = result.scalars().first()
    if trigger is None:
        raise HTTPException(status_code=404, detail="Trigger not found")
    if not trigger.enabled:
        raise HTTPException(status_code=403, detail="Trigger disabled")

    merged = dict(trigger.payload_template or {})
    if isinstance(body, dict):
        merged.update(body)

    run_id = await trigger_action(
        session=session,
        redis_pool=redis_pool,
        user_id=trigger.user_id,
        action=trigger.action,
        payload=merged,
        source_label=trigger.label,
    )
    trigger.last_triggered_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await session.commit()
    return WebhookFireResponse(status="queued", run_id=run_id)


@router.post("/automation/triggers/{trigger_id}/run", response_model=WebhookFireResponse)
async def run_trigger(
    trigger_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> WebhookFireResponse:
    result = await session.execute(
        select(UserWebhookToken).where(
            UserWebhookToken.id == trigger_id,
            UserWebhookToken.user_id == current_user.id,
        )
    )
    trigger = result.scalars().first()
    if trigger is None:
        raise HTTPException(status_code=404, detail="Trigger not found")
    if not trigger.enabled:
        raise HTTPException(status_code=403, detail="Trigger disabled")

    redis_pool = request.app.state.redis_pool
    payload = dict(trigger.payload_template or {})
    run_id = await trigger_action(
        session=session,
        redis_pool=redis_pool,
        user_id=current_user.id,
        action=trigger.action,
        payload=payload,
        source_label=trigger.label,
    )
    trigger.last_triggered_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await session.commit()
    return WebhookFireResponse(status="queued", run_id=run_id)


@router.get("/automation/schedules", response_model=ScheduleListResponse)
async def list_schedules(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ScheduleListResponse:
    stmt = select(UserSchedule).where(UserSchedule.user_id == current_user.id).order_by(desc(UserSchedule.created_at))
    result = await session.execute(stmt)
    rows = list(result.scalars().all())
    return ScheduleListResponse(items=[ScheduleResponse.model_validate(r) for r in rows])


@router.post("/automation/schedules", response_model=ScheduleResponse, status_code=201)
async def create_schedule(
    payload: ScheduleCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ScheduleResponse:
    next_run = compute_next_run(
        frequency=payload.frequency,
        hour=payload.hour,
        day_of_week=payload.day_of_week,
    )
    schedule = UserSchedule(
        user_id=current_user.id,
        label=payload.label,
        frequency=payload.frequency,
        hour=payload.hour,
        day_of_week=payload.day_of_week,
        action=payload.action,
        payload=payload.payload,
        next_run_at=next_run,
    )
    session.add(schedule)
    await session.commit()
    await session.refresh(schedule)
    return ScheduleResponse.model_validate(schedule)


@router.patch("/automation/schedules/{schedule_id}", response_model=ScheduleResponse)
async def update_schedule(
    schedule_id: uuid.UUID,
    payload: ScheduleUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> ScheduleResponse:
    result = await session.execute(
        select(UserSchedule).where(
            UserSchedule.id == schedule_id,
            UserSchedule.user_id == current_user.id,
        )
    )
    schedule = result.scalars().first()
    if schedule is None:
        raise HTTPException(status_code=404, detail="Schedule not found")
    data = payload.model_dump(exclude_unset=True)
    cadence_changed = any(k in data for k in ("frequency", "hour", "day_of_week"))
    for key, value in data.items():
        setattr(schedule, key, value)
    if cadence_changed:
        schedule.next_run_at = compute_next_run(
            frequency=schedule.frequency,
            hour=schedule.hour,
            day_of_week=schedule.day_of_week,
        )
    await session.commit()
    await session.refresh(schedule)
    return ScheduleResponse.model_validate(schedule)


@router.delete("/automation/schedules/{schedule_id}", status_code=204)
async def delete_schedule(
    schedule_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    result = await session.execute(
        select(UserSchedule).where(
            UserSchedule.id == schedule_id,
            UserSchedule.user_id == current_user.id,
        )
    )
    schedule = result.scalars().first()
    if schedule is None:
        raise HTTPException(status_code=404, detail="Schedule not found")
    await session.delete(schedule)
    await session.commit()


@router.get("/notifications", response_model=NotificationListResponse)
async def list_notifications(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
    unread_only: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> NotificationListResponse:
    from sqlalchemy import func

    stmt = select(Notification).where(Notification.user_id == current_user.id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await session.execute(count_stmt)).scalar_one()

    stmt = stmt.order_by(desc(Notification.created_at)).offset((page - 1) * page_size).limit(page_size)
    result = await session.execute(stmt)
    rows = list(result.scalars().all())
    return NotificationListResponse(
        items=[NotificationResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        has_more=(page * page_size) < total,
    )


@router.post("/notifications/read-all", status_code=204)
async def mark_all_read(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    from sqlalchemy import update

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    await session.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.read_at.is_(None))
        .values(read_at=now)
    )
    await session.commit()


@router.patch("/notifications/{notification_id}/read", response_model=NotificationResponse)
async def mark_read(
    notification_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> NotificationResponse:
    result = await session.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    notification = result.scalars().first()
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found")
    if notification.read_at is None:
        notification.read_at = datetime.now(timezone.utc).replace(tzinfo=None)
        await session.commit()
        await session.refresh(notification)
    return NotificationResponse.model_validate(notification)

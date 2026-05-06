import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from arq.connections import ArqRedis
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.models.company_event import CompanyEvent, EventStatus, EventType
from swarm.database.models.user_schedule import ScheduleFrequency, UserSchedule


def compute_next_run(
    *,
    frequency: ScheduleFrequency,
    hour: int,
    day_of_week: Optional[int],
    after: Optional[datetime] = None,
) -> datetime:
    now = (after or datetime.now(timezone.utc)).replace(tzinfo=None)
    candidate = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if frequency == ScheduleFrequency.DAILY:
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate

    target_dow = day_of_week if day_of_week is not None else 0
    days_ahead = (target_dow - candidate.weekday()) % 7
    candidate = candidate + timedelta(days=days_ahead)
    if candidate <= now:
        candidate += timedelta(days=7)
    return candidate


async def trigger_action(
    *,
    session: AsyncSession,
    redis_pool: ArqRedis,
    user_id: uuid.UUID,
    action: str,
    payload: dict,
    source_label: str,
) -> Optional[uuid.UUID]:
    if action != "content_generation":
        return None

    title = (payload.get("title") if isinstance(payload, dict) else None) or source_label
    description = (payload.get("description") if isinstance(payload, dict) else None) or (
        f"Automated run from {source_label}"
    )
    source_url = payload.get("source_url") if isinstance(payload, dict) else None

    event = CompanyEvent(
        owner_id=user_id,
        type=EventType.CNT,
        title=title,
        description=description,
        source_url=source_url,
        status=EventStatus.IN_PROGRESS,
    )
    session.add(event)
    await session.commit()
    await session.refresh(event)

    await redis_pool.enqueue_job("content_generation", str(event.id))
    return event.id


async def schedule_due_iter(session: AsyncSession):
    from sqlalchemy import select

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    stmt = select(UserSchedule).where(UserSchedule.enabled.is_(True), UserSchedule.next_run_at <= now)
    result = await session.execute(stmt)
    for schedule in result.scalars().all():
        yield schedule

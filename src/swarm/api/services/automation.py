import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from arq.connections import ArqRedis
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.models.company_event import CompanyEvent, EventStatus, EventType
from swarm.database.models.content_draft import ContentDraft, ContentStatus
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
    if action == "content_generation":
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
        try:
            from swarm.workers.tasks.notifications import create_automation_fired_notification

            await create_automation_fired_notification(
                session,
                user_id=user_id,
                label=source_label,
                action=action,
                redis_pool=redis_pool,
            )
        except Exception:
            logging.warning("Failed to create automation_fired notification")
        return event.id

    if action == "linkedin_publish":
        draft_id_str = payload.get("draft_id") if isinstance(payload, dict) else None
        if not draft_id_str:
            logging.warning("linkedin_publish action missing draft_id in payload")
            return None
        try:
            draft_id = uuid.UUID(str(draft_id_str))
        except ValueError:
            logging.warning("linkedin_publish action: invalid draft_id %s", draft_id_str)
            return None
        result = await session.execute(
            select(ContentDraft).where(
                ContentDraft.id == draft_id,
                ContentDraft.owner_id == user_id,
                ContentDraft.status == ContentStatus.APPROVED,
            )
        )
        draft = result.scalars().first()
        if not draft:
            logging.warning(
                "linkedin_publish: draft %s not found, not owned by user %s, or not approved",
                draft_id,
                user_id,
            )
            return None
        await session.execute(
            update(ContentDraft).where(ContentDraft.id == draft_id).values(status=ContentStatus.IN_PROGRESS)
        )
        await session.commit()
        await redis_pool.enqueue_job("linkedin_publishing", str(draft_id))
        try:
            from swarm.workers.tasks.notifications import create_automation_fired_notification

            await create_automation_fired_notification(
                session,
                user_id=user_id,
                label=source_label,
                action=action,
                redis_pool=redis_pool,
            )
        except Exception:
            logging.warning("Failed to create automation_fired notification")
        return None

    if action == "publish_approved_drafts":
        result = await session.execute(
            select(ContentDraft).where(
                ContentDraft.owner_id == user_id,
                ContentDraft.status == ContentStatus.APPROVED,
            )
        )
        drafts = result.scalars().all()
        if not drafts:
            logging.info("publish_approved_drafts: no approved drafts for user %s", user_id)
            return None
        draft_ids = [d.id for d in drafts]
        await session.execute(
            update(ContentDraft).where(ContentDraft.id.in_(draft_ids)).values(status=ContentStatus.IN_PROGRESS)
        )
        await session.commit()
        for did in draft_ids:
            await redis_pool.enqueue_job("linkedin_publishing", str(did))
        logging.info("publish_approved_drafts: enqueued %d drafts for user %s", len(draft_ids), user_id)
        try:
            from swarm.workers.tasks.notifications import create_automation_fired_notification

            await create_automation_fired_notification(
                session,
                user_id=user_id,
                label=source_label,
                action=action,
                count=len(draft_ids),
                redis_pool=redis_pool,
            )
        except Exception:
            logging.warning("Failed to create automation_fired notification")
        return None

    logging.warning("trigger_action: unknown action '%s'", action)
    return None


async def schedule_due_iter(session: AsyncSession):
    from sqlalchemy import select

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    stmt = select(UserSchedule).where(UserSchedule.enabled.is_(True), UserSchedule.next_run_at <= now)
    result = await session.execute(stmt)
    for schedule in result.scalars().all():
        yield schedule

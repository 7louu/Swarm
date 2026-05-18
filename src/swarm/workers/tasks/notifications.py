import json
import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.models.notification import Notification


async def create_draft_ready_notification(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    draft_id: uuid.UUID,
    title: str,
    redis_pool=None,
) -> Notification:
    payload = {"draft_id": str(draft_id), "title": title}
    return await _persist_and_push(
        session,
        user_id=user_id,
        notification_type="draft_ready",
        payload=payload,
        redis_pool=redis_pool,
    )


async def _persist_and_push(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    notification_type: str,
    payload: dict,
    redis_pool=None,
) -> Notification:
    notification = Notification(user_id=user_id, type=notification_type, payload=payload)
    session.add(notification)
    await session.commit()
    await session.refresh(notification)
    if redis_pool is not None:
        try:
            await redis_pool.enqueue_job(
                "push_notification",
                str(user_id),
                {
                    "id": str(notification.id),
                    "type": notification.type,
                    "payload": payload,
                },
            )
        except Exception:
            logging.exception("Failed to enqueue push_notification")
    return notification


async def create_automation_fired_notification(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    label: str,
    action: str,
    count: int = 1,
    redis_pool=None,
) -> Notification:
    payload = {"label": label, "action": action, "count": count}
    return await _persist_and_push(
        session,
        user_id=user_id,
        notification_type="automation_fired",
        payload=payload,
        redis_pool=redis_pool,
    )


async def create_linkedin_published_notification(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    draft_id: uuid.UUID,
    content_preview: str,
    redis_pool=None,
) -> Notification:
    payload = {"draft_id": str(draft_id), "content_preview": content_preview}
    return await _persist_and_push(
        session,
        user_id=user_id,
        notification_type="linkedin_published",
        payload=payload,
        redis_pool=redis_pool,
    )


async def create_calendar_event_notification(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    summary: str,
    start: str,
    html_link: str | None = None,
    redis_pool=None,
) -> Notification:
    payload = {"summary": summary, "start": start, "html_link": html_link}
    return await _persist_and_push(
        session,
        user_id=user_id,
        notification_type="calendar_event_created",
        payload=payload,
        redis_pool=redis_pool,
    )


async def push_notification(ctx, user_id: str, payload: dict) -> None:
    redis_store = ctx.get("redis_store")
    if redis_store is None:
        logging.warning("push_notification called without redis_store in ctx")
        return
    channel = f"notifications:{user_id}"
    try:
        await redis_store._conn.publish(channel, json.dumps(payload))
    except Exception:
        logging.exception("Failed to publish notification to %s", channel)

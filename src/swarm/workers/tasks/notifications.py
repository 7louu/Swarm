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
    payload = {
        "draft_id": str(draft_id),
        "title": title,
    }
    notification = Notification(user_id=user_id, type="draft_ready", payload=payload)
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

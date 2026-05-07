import logging

from swarm.api.services.automation import compute_next_run, schedule_due_iter, trigger_action


async def check_schedules(ctx) -> int:
    session_factory = ctx["db_session"]
    redis_pool = ctx.get("redis")
    fired = 0
    async with session_factory() as session:
        async for schedule in schedule_due_iter(session):
            try:
                await trigger_action(
                    session=session,
                    redis_pool=redis_pool,
                    user_id=schedule.user_id,
                    action=schedule.action,
                    payload=dict(schedule.payload or {}),
                    source_label=f"Schedule: {schedule.label}",
                )
                schedule.last_run_at = schedule.next_run_at
                schedule.next_run_at = compute_next_run(
                    frequency=schedule.frequency,
                    hour=schedule.hour,
                    day_of_week=schedule.day_of_week,
                )
                await session.commit()
                fired += 1
            except Exception:
                logging.exception("Failed to fire schedule %s", schedule.id)
                await session.rollback()
    return fired

from sqlalchemy.ext.asyncio import AsyncSession
from swarm.database.models.company_event import CompanyEvent, EventStatus
from swarm.database.models.content_draft import ContentPlatform
from swarm.utils.exceptions import EventAlreadyProcessingError, EventNotFoundError
from arq.connections import ArqRedis
from sqlalchemy import select
import uuid

class ContentGenerationService:
    def __init__(self, redis_pool: ArqRedis, db_session: AsyncSession):
        self.redis_pool = redis_pool
        self.db_session = db_session

    async def generate(self, event_id: uuid.UUID, platform: ContentPlatform) -> str:
        statement = await self.db_session.execute(
            select(CompanyEvent).where(CompanyEvent.id == event_id)
        )
        event = statement.scalars().first()

        if event is None or event.status == EventStatus.DELETED:
            raise EventNotFoundError("Event not found or has been deleted.")

        if event.status in [EventStatus.IN_PROGRESS, EventStatus.POSTED]:
            raise EventAlreadyProcessingError(f"Content generation is already {event.status.value} for this event.")

        event.status = EventStatus.IN_PROGRESS
        await self.db_session.commit()

        job = await self.redis_pool.enqueue_job(
            "content_generation",
            str(event_id),
            platform.value
        )
        return job.job_id



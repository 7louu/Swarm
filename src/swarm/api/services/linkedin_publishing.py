from sqlalchemy.ext.asyncio import AsyncSession
from swarm.database.models.content_draft import ContentDraft, ContentPlatform, ContentStatus
from swarm.utils.exceptions import DraftNotFoundError, DraftNotApprovedError, InvalidPlatformError
from arq.connections import ArqRedis
from sqlalchemy import select
import uuid

class LinkedinPublishService:
    def __init__(self, redis_pool: ArqRedis, db_session: AsyncSession):
        self.redis_pool = redis_pool
        self.db_session = db_session

    async def publish(self, draft_id: uuid.UUID) -> str:
        statement = await self.db_session.execute(
            select(ContentDraft).where(ContentDraft.id == draft_id)
        )
        draft = statement.scalars().first()

        if draft is None:
            raise DraftNotFoundError("Content draft not found.")

        if draft.platform != ContentPlatform.LNKD:
            raise InvalidPlatformError("Content draft is not for LinkedIn platform.")

        if draft.status != ContentStatus.APPROVED:
            raise DraftNotApprovedError("Content draft has not been approved for publishing.")

        draft.status = ContentStatus.IN_PROGRESS
        await self.db_session.commit()

        job = await self.redis_pool.enqueue_job(
            "linkedin_publishing",
            str(draft_id)
        )
        return job.job_id
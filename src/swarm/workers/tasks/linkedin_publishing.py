import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from swarm.database.models.content_draft import ContentDraft, ContentStatus
from swarm.database.models.linkedin_credential import LinkedinCredential


async def linkedin_publishing(ctx, draft_id) -> None:
    db_session = ctx["db_session"]
    linkedin_client = ctx["linkedin_client"]

    async with db_session() as session:
        draft_statement = await session.execute(select(ContentDraft).where(ContentDraft.id == uuid.UUID(draft_id)))
        content_draft = draft_statement.scalars().first()

        if not content_draft:
            logging.error(f"ContentDraft with ID {draft_id} not found")
            return None

        # Credentials are per-user: publish using the draft owner's LinkedIn
        # connection. Falls back to nothing if the owner never connected.
        credential_statement = await session.execute(
            select(LinkedinCredential).where(
                LinkedinCredential.user_id == content_draft.owner_id,
                LinkedinCredential.is_active.is_(True),
            )
        )
        credential = credential_statement.scalars().first()

        if not credential:
            logging.error(
                "No active LinkedIn credentials for draft owner %s (draft %s)",
                content_draft.owner_id,
                draft_id,
            )
            await session.execute(
                update(ContentDraft).where(ContentDraft.id == content_draft.id).values(status=ContentStatus.FAILED)
            )
            await session.commit()
            return None

        if credential.token_expires_at and credential.token_expires_at < datetime.now(timezone.utc).replace(
            tzinfo=None
        ):
            response = await linkedin_client.refresh_access_token(credential.refresh_token)
            if response:
                credential.access_token = response["access_token"]
                await session.execute(
                    update(LinkedinCredential)
                    .where(LinkedinCredential.id == credential.id)
                    .values(
                        access_token=response["access_token"],
                        refresh_token=response.get("refresh_token", credential.refresh_token),
                        token_expires_at=datetime.now(timezone.utc).replace(tzinfo=None)
                        + timedelta(seconds=response["expires_in"]),
                    )
                )
                await session.commit()
            else:
                logging.error(f"Failed to refresh access token for LinkedIn credentials {credential.id}")
                await session.execute(
                    update(ContentDraft).where(ContentDraft.id == content_draft.id).values(status=ContentStatus.FAILED)
                )
                await session.commit()
                return None

        publish_response = await linkedin_client.post_on_linkedin(
            access_token=credential.access_token,
            author_urn=f"urn:li:person:{credential.linkedin_user_id}",
            content=f"{content_draft.content}\n\n{' '.join(content_draft.hashtags)}",
        )

        if not publish_response:
            logging.error(f"Failed to publish draft {draft_id} on LinkedIn")
            await session.execute(
                update(ContentDraft).where(ContentDraft.id == content_draft.id).values(status=ContentStatus.FAILED)
            )
            await session.commit()
            return None

        await session.execute(
            update(ContentDraft)
            .where(ContentDraft.id == content_draft.id)
            .values(
                status=ContentStatus.POSTED,
                posted_at=datetime.now(timezone.utc).replace(tzinfo=None),
                platform_post_id=publish_response.get("id"),
            )
        )
        await session.commit()

        try:
            from swarm.workers.tasks.notifications import create_linkedin_published_notification

            await create_linkedin_published_notification(
                session,
                user_id=content_draft.owner_id,
                draft_id=content_draft.id,
                content_preview=content_draft.content[:80],
                redis_pool=ctx.get("redis"),
            )
        except Exception:
            logging.warning("Failed to create linkedin_published notification for draft %s", draft_id)

        return None

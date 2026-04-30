import logging
import uuid

from sqlalchemy import select, update

from swarm.database.models.company_event import CompanyEvent, EventStatus
from swarm.database.models.content_draft import (
    ContentDraft,
    ContentPlatform,
    ContentStatus,
)
from swarm.prompts.context import MarketingContext


async def content_generation(ctx, event_id) -> ContentDraft:
    db_session = ctx["db_session"]
    llm_service = ctx["llm_service"]
    context_builder = ctx["context_builder"]

    async with db_session() as session:
        statement = await session.execute(select(CompanyEvent).where(CompanyEvent.id == uuid.UUID(event_id)))
        company_event = statement.scalars().first()
        if not company_event:
            logging.error("CompanyEvent with ID %s not found", event_id)
            return None

        system_prompt = context_builder.get_system_prompt(
            agent_name="marketing", context=MarketingContext.from_defaults()
        )

        message = (
            f"Generate a LinkedIn post for the following event:\n\n"
            f"Title: {company_event.title}\n"
            f"Description: {company_event.description}\n"
            f"Source URL: {company_event.source_url}\n"
            f" Include 3-5 relevant hashtags to the event at the end of the post, "
            f"all the hashtags should be starting with # and should be placed on "
            f"one line separated by spaces at the end of the post."
        )

        logging.info("Generating content for event %s", event_id)

        try:
            response = await llm_service.generate_async(message=message, system_prompt=system_prompt, chat_history=[])

        except Exception as e:
            logging.error(
                "LLM failed to generate content for event %s, resetting event status to pending: %s",
                event_id,
                e,
                exc_info=True,
            )
            await session.execute(
                update(CompanyEvent).where(CompanyEvent.id == uuid.UUID(event_id)).values(status=EventStatus.PENDING)
            )
            await session.commit()
            return None

        response_lines = response.content.splitlines()
        content_lines = "\n".join(response_lines[:-1])
        hashtags_list = [tag for tag in response_lines[-1].split() if tag.startswith("#")]

        content_draft = ContentDraft(
            owner_id=company_event.owner_id,
            event_id=event_id,
            platform=ContentPlatform.LNKD,
            content=content_lines,
            status=ContentStatus.PENDING,
            hashtags=hashtags_list,
            generation_metadata={
                "model": llm_service.config.model_name,
                "response_time": response.generation_time_seconds,
                "input_tokens": response.input_tokens,
                "output_tokens": response.output_tokens,
                "event_type": company_event.type.value,
            },
        )

        if not content_draft.content:
            logging.error("Failed to generate content for event %s, resetting event status to pending", event_id)
            await session.execute(
                update(CompanyEvent).where(CompanyEvent.id == uuid.UUID(event_id)).values(status=EventStatus.PENDING)
            )
            await session.commit()
            return None

        session.add(content_draft)
        await session.execute(
            update(CompanyEvent).where(CompanyEvent.id == uuid.UUID(event_id)).values(status=EventStatus.COMPLETED)
        )
        await session.commit()

        telegram_client = ctx.get("telegram_client")
        if telegram_client:
            await telegram_client.send_draft_for_approval(
                draft_id=str(content_draft.id),
                content=content_draft.content,
                hashtags=content_draft.hashtags,
                platform=content_draft.platform.value,
            )

        return content_draft

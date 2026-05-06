import asyncio
import logging
import time
import uuid

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from sqlalchemy import select, update

from swarm.database.models.company_event import CompanyEvent, EventStatus
from swarm.database.models.content_draft import (
    ContentDraft,
    ContentPlatform,
    ContentStatus,
)
from swarm.integrations.llm.chat_model_factory import GroqChatModel

LLM_TIMEOUT_SECONDS = 60


async def content_generation(ctx, event_id) -> ContentDraft:
    db_session = ctx["db_session"]
    llm_config = ctx["llm_config"]
    context_builder = ctx["context_builder"]

    async with db_session() as session:
        statement = await session.execute(select(CompanyEvent).where(CompanyEvent.id == uuid.UUID(event_id)))
        company_event = statement.scalars().first()
        if not company_event:
            logging.error("CompanyEvent with ID %s not found", event_id)
            return None

        system_prompt = context_builder.get_system_prompt(
            agent_name="marketing", context=context_builder.build_marketing_context()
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

        chat_model = GroqChatModel(config=llm_config, role="supervisor")
        start_ts = time.monotonic()
        try:
            response: AIMessage = await asyncio.wait_for(
                chat_model.ainvoke([SystemMessage(content=system_prompt), HumanMessage(content=message)]),
                timeout=LLM_TIMEOUT_SECONDS,
            )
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
        elapsed = time.monotonic() - start_ts

        content = response.content if isinstance(response.content, str) else str(response.content)
        response_lines = content.splitlines()
        content_lines = "\n".join(response_lines[:-1])
        hashtags_list = [tag for tag in response_lines[-1].split() if tag.startswith("#")]

        usage = getattr(response, "usage_metadata", None)
        input_tokens = usage.get("input_tokens") if isinstance(usage, dict) else None
        output_tokens = usage.get("output_tokens") if isinstance(usage, dict) else None

        content_draft = ContentDraft(
            owner_id=company_event.owner_id,
            event_id=event_id,
            platform=ContentPlatform.LNKD,
            content=content_lines,
            status=ContentStatus.PENDING,
            hashtags=hashtags_list,
            generation_metadata={
                "model": chat_model.model_name,
                "response_time": elapsed,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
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
        await session.refresh(content_draft)

        try:
            from swarm.workers.tasks.notifications import create_draft_ready_notification

            await create_draft_ready_notification(
                session,
                user_id=content_draft.owner_id,
                draft_id=content_draft.id,
                title=company_event.title,
                redis_pool=ctx.get("redis"),
            )
        except Exception as exc:
            logging.warning("Failed to create draft_ready notification for draft %s: %s", content_draft.id, exc)

        return content_draft

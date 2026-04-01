from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from swarm.api.models.telegram import TelegramWebhookPayload, TelegramCallbackQuery, TelegramMessage
from swarm.api.services.dependencies import get_session
from swarm.database.models.content_draft import ContentDraft, ContentStatus
from swarm.integrations.telegram.client import TelegramClient
from swarm.integrations.telegram.config import (
    get_telegram_config,
    REJECTION_REASONS,
    REDIS_CUSTOM_REJECT_PREFIX,
    REDIS_CUSTOM_REJECT_TTL,
)
from datetime import datetime, UTC
import uuid
import logging

router = APIRouter()


def _build_rejection_keyboard(draft_id: str) -> dict:
    rows = [
        [{"text": reason, "callback_data": f"reason:{draft_id}:{reason}"}]
        for reason in REJECTION_REASONS
    ]
    rows.append([{"text": "Custom reason", "callback_data": f"custom:{draft_id}"}])
    return {"inline_keyboard": rows}


async def _get_draft(draft_id: str, session: AsyncSession) -> ContentDraft | None:
    statement = await session.execute(
        select(ContentDraft).where(ContentDraft.id == uuid.UUID(draft_id))
    )
    return statement.scalars().first()


@router.post("/telegram/webhook")
async def telegram_webhook(
    request: Request,
    payload: TelegramWebhookPayload,
    session: AsyncSession = Depends(get_session),
) -> dict:
    config = get_telegram_config()
    secret_header = request.headers.get("x-telegram-bot-api-secret-token")
    if secret_header != config.webhook_secret:
        raise HTTPException(status_code=403, detail="Invalid secret token")

    telegram_client = request.app.state.telegram_client
    redis_pool = request.app.state.redis_pool

    if payload.callback_query and payload.callback_query.message:
        await _handle_callback_query(payload.callback_query, telegram_client, redis_pool, session)
    elif payload.message and payload.message.text:
        await _handle_text_message(payload.message, telegram_client, redis_pool, session)

    return {"ok": True}


async def _handle_callback_query(
    callback_query: TelegramCallbackQuery,
    telegram_client: TelegramClient,
    redis_pool,
    session: AsyncSession,
) -> None:
    callback_id = callback_query.id
    data = callback_query.data or ""
    chat_id = str(callback_query.message.chat.id)
    message_id = callback_query.message.message_id
    original_text = callback_query.message.text or ""

    parts = data.split(":", 2)
    action = parts[0]

    handler_info = _CALLBACK_HANDLERS.get(action)
    if not handler_info or len(parts) != handler_info[1]:
        await telegram_client.answer_callback_query(callback_id, "Unknown action")
        return

    handler_fn = handler_info[0]
    response_text = await handler_fn(
        parts=parts,
        chat_id=chat_id,
        message_id=message_id,
        original_text=original_text,
        telegram_client=telegram_client,
        redis_pool=redis_pool,
        session=session,
    )
    await telegram_client.answer_callback_query(callback_id, response_text)


async def _on_approve(
    parts: list[str],
    chat_id: str,
    message_id: int,
    original_text: str,
    telegram_client: TelegramClient,
    session: AsyncSession,
    **_,
) -> str:
    draft_id = parts[1]
    draft = await _get_draft(draft_id, session)

    if not draft:
        logging.warning(f"Draft {draft_id} not found for approval")
        await telegram_client.edit_message_text(chat_id, message_id, "Draft not found.")
        return "Draft not found"

    if draft.status != ContentStatus.PENDING:
        await telegram_client.edit_message_text(
            chat_id, message_id, f"Draft already {draft.status.value}."
        )
        return f"Draft already {draft.status.value}"

    draft.status = ContentStatus.APPROVED
    draft.approved_at = datetime.now(UTC).replace(tzinfo=None)
    await session.commit()

    await telegram_client.edit_message_text(
        chat_id, message_id, f"<b>APPROVED</b>\n\n{original_text}"
    )
    logging.info(f"Draft {draft_id} approved via Telegram")
    return "Draft approved"


async def _on_reject(
    parts: list[str],
    chat_id: str,
    message_id: int,
    original_text: str,
    telegram_client: TelegramClient,
    **_,
) -> str | None:
    draft_id = parts[1]
    await telegram_client.edit_message_text(
        chat_id, message_id,
        f"<b>Select rejection reason:</b>\n\n{original_text}",
        reply_markup=_build_rejection_keyboard(draft_id),
    )
    return None


async def _on_reason(
    parts: list[str],
    chat_id: str,
    message_id: int,
    original_text: str,
    telegram_client: TelegramClient,
    session: AsyncSession,
    **_,
) -> str:
    draft_id = parts[1]
    reason = parts[2]
    return await _apply_rejection(draft_id, reason, chat_id, message_id, original_text, telegram_client, session)


async def _on_custom(
    parts: list[str],
    chat_id: str,
    message_id: int,
    telegram_client: TelegramClient,
    redis_pool,
    **_,
) -> str | None:
    draft_id = parts[1]
    redis_key = f"{REDIS_CUSTOM_REJECT_PREFIX}:{chat_id}"
    await redis_pool.set(redis_key, f"{draft_id}:{message_id}", ex=REDIS_CUSTOM_REJECT_TTL)
    await telegram_client.send_message(chat_id, "Please type your rejection reason:")
    return None


_CALLBACK_HANDLERS: dict[str, tuple] = {
    "approve": (_on_approve, 2),
    "reject": (_on_reject, 2),
    "reason": (_on_reason, 3),
    "custom": (_on_custom, 2),
}


async def _handle_text_message(
    message: TelegramMessage,
    telegram_client: TelegramClient,
    redis_pool,
    session: AsyncSession,
) -> None:
    chat_id = str(message.chat.id)
    text = message.text

    redis_key = f"{REDIS_CUSTOM_REJECT_PREFIX}:{chat_id}"
    pending = await redis_pool.get(redis_key)
    if not pending:
        return

    await redis_pool.delete(redis_key)
    pending_str = pending.decode() if isinstance(pending, bytes) else pending
    draft_id, message_id_str = pending_str.split(":", 1)
    message_id = int(message_id_str)

    await _apply_rejection(draft_id, text, chat_id, message_id, None, telegram_client, session)


async def _apply_rejection(
    draft_id: str,
    reason: str,
    chat_id: str,
    message_id: int,
    original_text: str | None,
    telegram_client: TelegramClient,
    session: AsyncSession,
) -> str:
    draft = await _get_draft(draft_id, session)

    if not draft:
        logging.warning(f"Draft {draft_id} not found for rejection")
        await telegram_client.edit_message_text(chat_id, message_id, "Draft not found.")
        return "Draft not found"

    if draft.status != ContentStatus.PENDING:
        await telegram_client.edit_message_text(
            chat_id, message_id, f"Draft already {draft.status.value}."
        )
        return f"Draft already {draft.status.value}"

    draft.status = ContentStatus.REJECTED
    draft.rejection_reason = reason
    await session.commit()

    display_text = original_text or f"Draft {draft_id}"
    await telegram_client.edit_message_text(
        chat_id, message_id, f"<b>REJECTED:</b> {reason}\n\n{display_text}"
    )
    logging.info(f"Draft {draft_id} rejected via Telegram: {reason}")
    return "Draft rejected"

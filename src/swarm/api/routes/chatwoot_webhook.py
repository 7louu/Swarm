import hashlib
import hmac
import logging
import os

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from swarm.api.models.webhook_event_model import ChatwootWebhookPayload
from swarm.api.services.conversation import ConversationService
from swarm.api.services.dependencies import get_conversation_service

router = APIRouter()

_WEBHOOK_SECRET: str | None = os.environ.get("SWARM_CHATWOOT_WEBHOOK_SECRET") or None


def _verify_chatwoot_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not _WEBHOOK_SECRET:
        return True
    if not signature_header:
        return False
    expected = hmac.new(_WEBHOOK_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


@router.post("/chatwoot/webhook")
async def chatwoot_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    conversation_service: ConversationService = Depends(get_conversation_service),
) -> dict:
    raw_body = await request.body()
    signature = request.headers.get("X-Chatwoot-Signature")

    if not _WEBHOOK_SECRET:
        logging.warning("SWARM_CHATWOOT_WEBHOOK_SECRET is not set — webhook requests are not authenticated.")
    elif not _verify_chatwoot_signature(raw_body, signature):
        logging.warning("Chatwoot webhook signature verification failed")
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        payload = ChatwootWebhookPayload.model_validate_json(raw_body)
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid webhook payload")

    try:
        if payload.event == "message_created" and payload.message_type.value == "incoming":
            logging.info("Message from %s: %s", payload.sender.name, payload.content)

            background_tasks.add_task(
                conversation_service.handle_incoming_message,
                payload.conversation.id,
                payload.content,
            )
            return {
                "status": "success",
                "message": "Message created event processed successfully",
            }

        return {"status": "ignored", "reason": "Not an incoming message_created event"}

    except Exception:
        logging.exception("Error processing webhook event")
        raise HTTPException(status_code=500, detail="Internal server error")

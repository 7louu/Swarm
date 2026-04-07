import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from swarm.api.models.webhook_event_model import ChatwootWebhookPayload
from swarm.api.services.conversation import ConversationService
from swarm.api.services.dependencies import get_conversation_service

router = APIRouter()


@router.post("/chatwoot/webhook")
async def chatwoot_webhook(
    payload: ChatwootWebhookPayload,
    background_tasks: BackgroundTasks,
    conversation_service: ConversationService = Depends(get_conversation_service),
) -> dict:
    try:
        if payload.event == "message_created" and payload.message_type.value == "incoming":
            logging.info(f"Message from {payload.sender.name}: {payload.content}")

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

    except Exception as e:
        logging.error(f"Error processing webhook event: {e}")
        raise HTTPException(status_code=500, detail=str(e))

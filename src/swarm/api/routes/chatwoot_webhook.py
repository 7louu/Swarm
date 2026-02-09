from fastapi import APIRouter, HTTPException
from swarm.api.models.webhook_event_model import ChatwootWebhookPayload
from swarm.integrations.llm.service import LLMService
import logging

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/chatwoot/webhook")
async def chatwoot_webhook(payload: ChatwootWebhookPayload):
    try:
        if payload.event == "message_created" and payload.message_type.value == "incoming":
            logger.info(f"Message from {payload.contact.name}: {payload.content}")

            response = await LLMService.generate_async(payload.content)

            return {"status": "success", "message": "Message created event processed successfully"}

        return {"status": "ignored", "reason": "Not an incoming message_created event"}

    except Exception as e:
      logger.error(f'Error processing webhook event: {e}')
      raise HTTPException(status_code=500, detail=str(e))

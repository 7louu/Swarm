from fastapi import APIRouter, HTTPException
from swarm.api.models.webhook_event_model import ChatwootWebhookPayload
from swarm.api.services.chatwoot_client import ChatwootClient
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.service import LLMService
import logging
import os

router = APIRouter()

llm_service = LLMService(config=LLMIntegrationConfig())

@router.post("/chatwoot/webhook")
async def chatwoot_webhook(payload: ChatwootWebhookPayload):
    try:
        if payload.event == "message_created" and payload.message_type.value == "incoming":
            logging.info(f"Message from {payload.contact.name}: {payload.content}")

            llm_response = await llm_service.generate_async(payload.content)

            async with ChatwootClient(
                base_url=os.getenv("SWARM_CHATWOOT_BASE_URL"),
                api_key=os.getenv("SWARM_CHATWOOT_API_KEY"),
                account_id=int(os.getenv("SWARM_CHATWOOT_ACCOUNT_ID"))
            ) as chatwoot_client:
                await chatwoot_client.send_message(
                    conversation_id=payload.conversation.display_id,
                    message=llm_response.content
                )

            return {"status": "success", "message": "Message created event processed successfully"}

        return {"status": "ignored", "reason": "Not an incoming message_created event"}

    except Exception as e:
      logging.error(f'Error processing webhook event: {e}')
      raise HTTPException(status_code=500, detail=str(e))

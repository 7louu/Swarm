from dotenv import load_dotenv
load_dotenv()

from fastapi import APIRouter, HTTPException, BackgroundTasks
from swarm.api.models.webhook_event_model import ChatwootWebhookPayload
from swarm.api.services.chatwoot_client import ChatwootClient
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.service import LLMService
import logging
import os


router = APIRouter()

llm_service = LLMService(config=LLMIntegrationConfig())
chatwoot_client = ChatwootClient(
    base_url=os.getenv("SWARM_CHATWOOT_BASE_URL"),
    api_key=os.getenv("SWARM_CHATWOOT_API_KEY"),
    account_id=int(os.getenv("SWARM_CHATWOOT_ACCOUNT_ID"))
)

@router.post("/chatwoot/webhook")
async def chatwoot_webhook(payload: ChatwootWebhookPayload, background_tasks: BackgroundTasks):
    try:
        if payload.event == "message_created" and payload.message_type.value == "incoming":
            logging.info(f"Message from {payload.sender.name}: {payload.content}")

            background_tasks.add_task(
                process_message,
                llm_service,
                ChatwootClient(
                    base_url=os.getenv("SWARM_CHATWOOT_BASE_URL"),
                    api_key=os.getenv("SWARM_CHATWOOT_API_KEY"),
                    account_id=int(os.getenv("SWARM_CHATWOOT_ACCOUNT_ID"))
                ),
                payload.conversation.id,
                payload.content,
                payload.sender.name
            )

            return {"status": "success", "message": "Message created event processed successfully"}

        return {"status": "ignored", "reason": "Not an incoming message_created event"}

    except Exception as e:
      logging.error(f'Error processing webhook event: {e}')
      raise HTTPException(status_code=500, detail=str(e))

async def process_message(
        llm_service: LLMService,
        chatwoot_client: ChatwootClient,
        conversation_id: int,
        message: str,
        contact_name: str
) -> None:
    try:
        llm_response = await llm_service.generate_async(message)
        await chatwoot_client.send_message(
                conversation_id,
                llm_response.content
            )
    except Exception as e:
      logging.error(f'Something went wrong: {e}')
    finally:
        await chatwoot_client.close()




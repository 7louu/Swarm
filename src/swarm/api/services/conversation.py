from swarm.integrations.chatwoot.client import ChatwootClient
from swarm.integrations.llm.service import LLMService
import logging

class ConversationService:
    def __init__(self, chatwoot_client: ChatwootClient, llm_service: LLMService, system_prompt: str):
        self.chatwoot_client = chatwoot_client
        self.llm_service = llm_service
        self.system_prompt = system_prompt

    async def handle_incoming_message(self, conversation_id: int, message: str) -> None:
        try:
            await self.chatwoot_client.toggle_typing(conversation_id, typing_status="on")
            llm_response = await self.llm_service.generate_async(message, system_prompt=self.system_prompt)
            await self.chatwoot_client.send_message(
                conversation_id,
                llm_response.content
            )
        except Exception as e:
            logging.error(f'Something went wrong: {e}')
        finally:
            await self.chatwoot_client.toggle_typing(conversation_id, typing_status="off")

from swarm.api.services.chatwoot_client import ChatwootClient
from swarm.integrations.llm.service import LLMService
from swarm.prompts.prompt_manager import PromptManager
import logging

class ConversationService:
    def __init__(self, chatwoot_client: ChatwootClient, llm_service: LLMService, prompt_manager: PromptManager):
        self.chatwoot_client = chatwoot_client
        self.prompt_manager = prompt_manager
        self.llm_service = llm_service

    async def handle_incoming_message(self, conversation_id: int, message: str) -> None:
        try:
            await self.chatwoot_client.toggle_typing(conversation_id, typing_status="on")
            system_prompt = self.prompt_manager.get_system_prompt(
                agent_name="sales",
                context=SalesContext(
                    #TODO : add a function to automatically populate context
                    # and context object type because i'm lazy
                )
            )
            llm_response = await self.llm_service.generate_async(message, system_prompt=system_prompt)
            await self.chatwoot_client.send_message(
                conversation_id,
                llm_response.content
            )
        except Exception as e:
            logging.error(f'Something went wrong: {e}')
        finally:
            await self.chatwoot_client.toggle_typing(conversation_id, typing_status="off")

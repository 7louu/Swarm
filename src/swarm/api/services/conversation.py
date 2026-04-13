import logging
from typing import TYPE_CHECKING, Optional

from swarm.integrations.chatwoot.client import ChatwootClient
from swarm.integrations.llm.service import LLMService

if TYPE_CHECKING:
    from swarm.agents.tool_registry import ToolRegistry
    from swarm.integrations.qdrant.client import QdrantService
    from swarm.memory import RedisStore
    from swarm.prompts.context_builder import ContextBuilder
    from swarm.prompts.prompt_manager import PromptManager


class ConversationService:
    def __init__(
        self,
        chatwoot_client: ChatwootClient,
        llm_service: Optional[LLMService] = None,
        system_prompt: Optional[str] = None,
        # Ticket D: New graph-based parameters
        redis_store: Optional["RedisStore"] = None,
        agent_graph=None,
        context_builder: Optional["ContextBuilder"] = None,
        router_llm=None,
        tool_registry: Optional["ToolRegistry"] = None,
        prompt_manager: Optional["PromptManager"] = None,
        qdrant_service: Optional["QdrantService"] = None,
    ):
        """Initialize ConversationService with support for both legacy and graph-based flows.

        Legacy parameters (backward compatible):
            chatwoot_client: Chatwoot API client.
            llm_service: LLM service for direct generation.
            system_prompt: System prompt for direct LLM calls.

        Graph-based parameters (Ticket D+):
            redis_store: Redis store for session management.
            agent_graph: Compiled LangGraph StateGraph.
            context_builder: ContextBuilder factory.
            router_llm: Router LLM (OpenRouterChatModel).
            tool_registry: Tool registry for agent tools.
            prompt_manager: Prompt manager for rendering templates.
            qdrant_service: Qdrant service for knowledge search.
        """
        self.chatwoot_client = chatwoot_client
        self.llm_service = llm_service
        self.system_prompt = system_prompt

        # Graph-based
        self.redis_store = redis_store
        self.agent_graph = agent_graph
        self.context_builder = context_builder
        self.router_llm = router_llm
        self.tool_registry = tool_registry
        self.prompt_manager = prompt_manager
        self.qdrant_service = qdrant_service

    async def handle_incoming_message(self, conversation_id: int, message: str) -> None:
        """Handle incoming message from Chatwoot.

        Currently uses legacy LLM service. Will be refactored to use StateGraph in Phase 3 (Step 8).
        """
        try:
            await self.chatwoot_client.toggle_typing(conversation_id, typing_status="on")
            llm_response = await self.llm_service.generate_async(message, system_prompt=self.system_prompt)
            await self.chatwoot_client.send_message(conversation_id, llm_response.content)
        except Exception as e:
            logging.error(f"Something went wrong: {e}")
        finally:
            await self.chatwoot_client.toggle_typing(conversation_id, typing_status="off")

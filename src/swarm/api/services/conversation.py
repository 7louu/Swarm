import logging
import time
from datetime import datetime
from typing import Optional

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from swarm.agents.state import AgentState
from swarm.agents.tool_registry import ToolRegistry
from swarm.integrations.chatwoot.client import ChatwootClient
from swarm.integrations.llm.service import LLMService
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
        redis_store: Optional["RedisStore"] = None,
        agent_graph=None,
        context_builder: Optional["ContextBuilder"] = None,
        router_llm=None,
        tool_registry: Optional["ToolRegistry"] = None,
        prompt_manager: Optional["PromptManager"] = None,
        qdrant_service: Optional["QdrantService"] = None,
    ):
        self.chatwoot_client = chatwoot_client
        self.llm_service = llm_service
        self.system_prompt = system_prompt
        self.redis_store = redis_store
        self.agent_graph = agent_graph
        self.context_builder = context_builder
        self.router_llm = router_llm
        self.tool_registry = tool_registry
        self.prompt_manager = prompt_manager
        self.qdrant_service = qdrant_service

    @staticmethod
    def _dict_to_base_message(msg_dict: dict) -> BaseMessage:
        msg_type = msg_dict.get("type", "").lower()
        content = msg_dict.get("content", "")

        if msg_type == "human":
            return HumanMessage(content=content)
        elif msg_type == "ai":
            return AIMessage(content=content)
        elif msg_type == "system":
            return SystemMessage(content=content)
        else:
            return HumanMessage(content=content)

    @staticmethod
    def _base_message_to_dict(msg: BaseMessage) -> dict:
        msg_type_map = {
            "human": "human",
            "ai": "ai",
            "system": "system",
        }
        msg_type = msg_type_map.get(msg.type, msg.type)

        return {
            "type": msg_type,
            "content": msg.content,
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def handle_incoming_message(self, conversation_id: int, message: str) -> None:
        session_id = f"chatwoot:{conversation_id}"
        start_time = time.time()

        try:
            await self.chatwoot_client.toggle_typing(conversation_id, typing_status="on")

            logging.info(
                "ConversationService: started processing message",
                extra={"session_id": session_id, "conversation_id": conversation_id, "message_length": len(message)},
            )

            messages_dicts = await self.redis_store.get_messages(str(conversation_id))
            messages: list[BaseMessage] = [
                self._dict_to_base_message(msg_dict) for msg_dict in messages_dicts
            ]
            messages.append(HumanMessage(content=message))

            current_agent = await self.redis_store.get_current_agent(str(conversation_id))

            state: AgentState = {
                "messages": messages,
                "current_agent": current_agent or "router",
                "classification": "",
                "session_id": session_id,
                "transfer_requested": False,
                "classification_confidence": 0.0,
            }

            config = {
                "configurable": {
                    "context_builder": self.context_builder,
                    "router_llm": self.router_llm,
                    "prompt_manager": self.prompt_manager,
                    "tool_registry": self.tool_registry,
                    "qdrant_service": self.qdrant_service,
                }
            }

            result = await self.agent_graph.ainvoke(state, config=config)

            final_messages: list[BaseMessage] = result.get("messages", [])
            if final_messages:
                last_msg = final_messages[-1]
                if isinstance(last_msg, AIMessage):
                    await self.chatwoot_client.send_message(
                        conversation_id, last_msg.content
                    )

            for msg in final_messages:
                msg_dict = self._base_message_to_dict(msg)
                await self.redis_store.add_message(str(conversation_id), msg_dict)

            final_agent = result.get("current_agent", "router")
            await self.redis_store.set_current_agent(str(conversation_id), final_agent)

            elapsed = time.time() - start_time
            logging.info(
                "ConversationService: message processed successfully",
                extra={
                    "session_id": session_id,
                    "duration_seconds": elapsed,
                    "final_agent": final_agent,
                },
            )

        except KeyError as e:
            elapsed = time.time() - start_time
            logging.error(
                f"ConversationService: config key error: {str(e)}",
                extra={"session_id": session_id, "duration_seconds": elapsed},
            )
            error_msg = "[Configuration error. Please contact support.]"
            try:
                await self.chatwoot_client.send_message(conversation_id, error_msg)
            except Exception as send_err:
                logging.error(
                    f"ConversationService: failed to send error message: {type(send_err).__name__}",
                    extra={"session_id": session_id},
                )
        except Exception as e:
            elapsed = time.time() - start_time
            logging.exception(
                f"ConversationService: graph execution error: {type(e).__name__}: {str(e)}",
                extra={"session_id": session_id, "duration_seconds": elapsed},
            )
            error_msg = "[An error occurred. Please try again.]"
            try:
                await self.chatwoot_client.send_message(conversation_id, error_msg)
            except Exception as send_err:
                logging.error(
                    f"ConversationService: failed to send error message: {type(send_err).__name__}",
                    extra={"session_id": session_id},
                )
        finally:
            try:
                await self.chatwoot_client.toggle_typing(conversation_id, typing_status="off")
            except Exception as e:
                logging.error(
                    f"ConversationService: failed to toggle typing off: {type(e).__name__}",
                    extra={"session_id": session_id},
                )

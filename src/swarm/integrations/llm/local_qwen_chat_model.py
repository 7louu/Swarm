from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from langchain_core.callbacks import CallbackManagerForLLMRun, AsyncCallbackManagerForLLMRun
from pydantic import ConfigDict
from swarm.integrations.llm.service import LLMService
from typing import Optional, List, Any, Tuple


class LocalQwenChatModel(BaseChatModel):
    llm_service: LLMService
    adapter_name: Optional[str] = None

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @property
    def _llm_type(self) -> str:
        return "local-qwen"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        user_message, chat_history, system_prompt = self._parse_messages(messages)

        response = self.llm_service.generate_response(
            message=user_message,
            chat_history=chat_history,
            system_prompt=system_prompt,
            adapter_name=self.adapter_name,
        )

        return ChatResult(generations=[
            ChatGeneration(message=AIMessage(content=response.content))
        ])

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        user_message, chat_history, system_prompt = self._parse_messages(messages)

        response = await self.llm_service.generate_async(
            message=user_message,
            chat_history=chat_history,
            system_prompt=system_prompt,
            adapter_name=self.adapter_name,
        )

        return ChatResult(generations=[
            ChatGeneration(message=AIMessage(content=response.content))
        ])

    @staticmethod
    def _parse_messages(
        messages: List[BaseMessage],
    ) -> Tuple[str, Optional[List[dict]], Optional[str]]:
        system_prompt = None
        chat_history = []
        user_message = ""

        for msg in messages:
            if isinstance(msg, SystemMessage):
                system_prompt = msg.content
            elif isinstance(msg, HumanMessage):
                if user_message:
                    chat_history.append({"role": "user", "content": user_message})
                user_message = msg.content
            elif isinstance(msg, AIMessage):
                chat_history.append({"role": "assistant", "content": msg.content})
            elif isinstance(msg, ToolMessage):
                chat_history.append({"role": "tool", "content": msg.content})

        if not user_message:
            raise ValueError("Messages must contain at least one HumanMessage.")

        return user_message, chat_history or None, system_prompt

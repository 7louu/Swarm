import json
from typing import Any, List, Optional, Tuple

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import ConfigDict

from swarm.integrations.llm.base import BaseLLMService


class LocalQwenChatModel(BaseChatModel):
    llm_service: BaseLLMService
    adapter_name: Optional[str] = None
    temperature: Optional[float] = None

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
        tools = kwargs.get("tools")

        response = self.llm_service.generate_response(
            message=user_message,
            chat_history=chat_history,
            system_prompt=system_prompt,
            adapter_name=self.adapter_name,
            tools=tools,
            temperature=self.temperature,
        )

        ai_message = AIMessage(content=response.content, tool_calls=response.tool_calls)
        return ChatResult(generations=[ChatGeneration(message=ai_message)])

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        user_message, chat_history, system_prompt = self._parse_messages(messages)
        tools = kwargs.get("tools")

        response = await self.llm_service.generate_async(
            message=user_message,
            chat_history=chat_history,
            system_prompt=system_prompt,
            adapter_name=self.adapter_name,
            tools=tools,
            temperature=self.temperature,
        )

        ai_message = AIMessage(content=response.content, tool_calls=response.tool_calls)
        return ChatResult(generations=[ChatGeneration(message=ai_message)])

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
                entry = {"role": "assistant", "content": msg.content}
                if msg.tool_calls:
                    entry["tool_calls"] = [
                        {
                            "id": tc["id"],
                            "type": "function",
                            "function": {
                                "name": tc["name"],
                                "arguments": json.dumps(tc["args"]),
                            },
                        }
                        for tc in msg.tool_calls
                    ]
                chat_history.append(entry)
            elif isinstance(msg, ToolMessage):
                chat_history.append({"role": "tool", "content": msg.content, "tool_call_id": msg.tool_call_id})

        if not user_message:
            raise ValueError("Messages must contain at least one HumanMessage.")

        return user_message, chat_history or None, system_prompt

    def bind_tools(
        self,
        tools: List[Any],
        **kwargs: Any,
    ) -> Runnable[Any, BaseMessage]:
        formatted = [convert_to_openai_tool(t) for t in tools]
        return self.bind(tools=formatted, **kwargs)

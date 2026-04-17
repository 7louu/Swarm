import asyncio
import json
from typing import Any, List, Optional

import requests
from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from swarm.integrations.llm.config import OpenRouterConfig


class OpenRouterChatModel(BaseChatModel):
    config: OpenRouterConfig

    @property
    def _llm_type(self) -> str:
        return "openrouter"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        payload = {
            "model": self.config.openrouter_model,
            "messages": [self._to_openai_message(m) for m in messages],
        }
        if stop:
            payload["stop"] = stop
        if "tools" in kwargs:
            payload["tools"] = kwargs["tools"]
        if "tool_choice" in kwargs:
            payload["tool_choice"] = kwargs["tool_choice"]

        response = requests.post(
            url=self.config.openrouter_base_url,
            headers={
                "Authorization": f"Bearer {self.config.openrouter_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self.config.openrouter_timeout,
        )
        response.raise_for_status()

        choice = response.json()["choices"][0]["message"]
        content = choice.get("content", "") or ""

        raw_tool_calls = choice.get("tool_calls") or []
        tool_calls = [
            {
                "name": tc["function"]["name"],
                "args": json.loads(tc["function"]["arguments"]),
                "id": tc["id"],
            }
            for tc in raw_tool_calls
        ]

        msg = AIMessage(content=content, tool_calls=tool_calls) if tool_calls else AIMessage(content=content)
        return ChatResult(generations=[ChatGeneration(message=msg)])

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        return await asyncio.to_thread(self._generate, messages, stop, run_manager, **kwargs)

    @staticmethod
    def _to_openai_message(message: BaseMessage) -> dict:
        if isinstance(message, SystemMessage):
            return {"role": "system", "content": message.content}
        if isinstance(message, AIMessage):
            msg = {"role": "assistant", "content": message.content}
            if message.tool_calls:
                msg["tool_calls"] = [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": json.dumps(tc["args"]),
                        },
                    }
                    for tc in message.tool_calls
                ]
            return msg
        if isinstance(message, ToolMessage):
            return {
                "role": "tool",
                "content": message.content,
                "tool_call_id": message.tool_call_id,
            }
        return {"role": "user", "content": message.content}

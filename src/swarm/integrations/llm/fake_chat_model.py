from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, AsyncIterator, List, Literal, Optional

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from pydantic import ConfigDict, PrivateAttr

from swarm.integrations.llm.base import BaseLLMService
from swarm.utils.response import ModelResponse

Role = Literal["agent", "supervisor"]

_AGENT_KEYWORDS = {
    "tech_support": ("billing", "refund", "tech", "bug", "error", "broken", "support", "ticket"),
    "sales": ("sale", "deal", "lead", "pricing", "quote", "demo", "buy", "purchase"),
    "project_manager": ("project", "task", "deadline", "milestone", "assignee", "schedule"),
    "marketing": ("linkedin", "post", "draft", "campaign", "content", "blog", "newsletter"),
}

_AGENT_REPLIES = {
    "tech_support": "Acknowledged. Filed ticket and routed to engineering.",
    "sales": "Acknowledged. Captured the lead and scheduled follow-up.",
    "project_manager": "Acknowledged. Created project entry and assigned owners.",
    "marketing": "Acknowledged. Draft prepared and queued for review.",
}


def _last_user_text(messages: List[BaseMessage]) -> str:
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            content = msg.content
            if isinstance(content, str):
                return content.lower()
            if isinstance(content, list):
                return " ".join(p.get("text", "") for p in content if isinstance(p, dict)).lower()
    return ""


def _classify(text: str) -> str:
    for agent, kws in _AGENT_KEYWORDS.items():
        if any(kw in text for kw in kws):
            return agent
    return "tech_support"


def _supervisor_payload(messages: List[BaseMessage]) -> str:
    target = _classify(_last_user_text(messages))
    return json.dumps({"next_agent": target, "reasoning": f"matched keyword for {target}"})


def _agent_payload(messages: List[BaseMessage], role_hint: Optional[str] = None) -> str:
    target = role_hint or _classify(_last_user_text(messages))
    return _AGENT_REPLIES.get(target, _AGENT_REPLIES["tech_support"])


class FakeChatModel(BaseChatModel):
    role: Role = "agent"
    agent_hint: Optional[str] = None

    _tools: List[Any] = PrivateAttr(default_factory=list)

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @property
    def _llm_type(self) -> str:
        return "fake"

    def _payload(self, messages: List[BaseMessage]) -> str:
        if self.role == "supervisor":
            return _supervisor_payload(messages)
        return _agent_payload(messages, self.agent_hint)

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self._payload(messages)))])

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self._payload(messages)))])

    async def _astream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        text = self._payload(messages)
        chunks = re.findall(r"\S+\s*", text) or [text]
        for chunk in chunks:
            yield ChatGenerationChunk(message=AIMessageChunk(content=chunk))

    def bind_tools(self, tools: List[Any], **kwargs: Any) -> Runnable[Any, BaseMessage]:
        self._tools = list(tools)
        return self


class FakeLLMService(BaseLLMService):
    is_loaded: bool = True
    model_info = {"model_name": "fake", "quantization": "none", "device": "cpu"}

    async def ping(self) -> bool:
        return True

    async def generate_async(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        return _build_model_response(message)

    def generate_response(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        return _build_model_response(message)


def _build_model_response(message: str) -> ModelResponse:
    target = _classify(message.lower())
    content = _AGENT_REPLIES[target]
    return ModelResponse(
        content=content,
        model_name="fake",
        generation_time_seconds=0.0,
        input_tokens=len(message.split()),
        output_tokens=len(content.split()),
        finish_reason="stop",
        created_at=datetime.now(timezone.utc),
    )

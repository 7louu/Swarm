import logging
from typing import Any, AsyncIterator, List, Literal, Optional

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langchain_core.outputs import ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.utils.function_calling import convert_to_openai_tool
from langchain_groq import ChatGroq
from pydantic import ConfigDict, PrivateAttr

from swarm.integrations.llm.base import BaseLLMService
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.local_qwen_chat_model import LocalQwenChatModel

Role = Literal["agent", "supervisor"]


class GroqChatModel(BaseChatModel):
    config: LLMIntegrationConfig
    role: Role = "agent"
    adapter_name: Optional[str] = None

    _client: Any = PrivateAttr(default=None)
    _model_name: str = PrivateAttr(default="")

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def model_post_init(self, __context: Any) -> None:
        if self.adapter_name is not None:
            logging.warning(
                "adapter_name=%s was provided but Groq backend does not support local adapters; ignoring.",
                self.adapter_name,
            )

        self._model_name = (
            self.config.groq_supervisor_model if self.role == "supervisor" else self.config.groq_agent_model
        )
        self._client = ChatGroq(
            model=self._model_name,
            api_key=self.config.groq_api_key,
            temperature=self.config.groq_temperature,
            max_tokens=self.config.groq_max_tokens,
            timeout=self.config.groq_request_timeout,
        )

    @property
    def _llm_type(self) -> str:
        return "groq"

    @property
    def model_name(self) -> str:
        return self._model_name

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        try:
            return self._client._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        except Exception as exc:
            self._maybe_reraise_rate_limit(exc)
            raise

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        try:
            return await self._client._agenerate(messages, stop=stop, run_manager=run_manager, **kwargs)
        except Exception as exc:
            self._maybe_reraise_rate_limit(exc)
            raise

    async def _astream(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[AsyncCallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> AsyncIterator[ChatGenerationChunk]:
        try:
            async for chunk in self._client._astream(messages, stop=stop, run_manager=run_manager, **kwargs):
                yield chunk
        except Exception as exc:
            self._maybe_reraise_rate_limit(exc)
            raise

    @staticmethod
    def _maybe_reraise_rate_limit(exc: Exception) -> None:
        """If `exc` is a 429, re-raise with retry-after info appended."""
        status = getattr(exc, "status_code", None) or getattr(getattr(exc, "response", None), "status_code", None)
        if status != 429:
            return
        retry_after = None
        response = getattr(exc, "response", None)
        if response is not None:
            headers = getattr(response, "headers", None)
            if headers is not None:
                retry_after = headers.get("retry-after") or headers.get("Retry-After")
        suffix = f" (retry-after={retry_after}s)" if retry_after else ""
        raise RuntimeError(f"Groq rate limit hit (HTTP 429){suffix}: {exc}") from exc

    def bind_tools(
        self,
        tools: List[Any],
        **kwargs: Any,
    ) -> Runnable[Any, BaseMessage]:
        formatted = [convert_to_openai_tool(t) for t in tools]
        return self.bind(tools=formatted, **kwargs)


def make_chat_model(
    role: Role,
    config: Optional[LLMIntegrationConfig],
    llm_service: Optional[BaseLLMService] = None,
    adapter_name: Optional[str] = None,
) -> BaseChatModel:
    backend = config.local_llm_backend if config is not None else "transformers"

    if backend == "fake":
        from swarm.integrations.llm.fake_chat_model import FakeChatModel

        return FakeChatModel(role=role)

    if backend == "groq":
        if config is None:
            raise ValueError("LLMIntegrationConfig is required for the groq backend.")
        return GroqChatModel(config=config, role=role, adapter_name=adapter_name)

    if llm_service is None:
        raise ValueError(f"llm_service is required for backend={backend!r}.")
    return LocalQwenChatModel(llm_service=llm_service, adapter_name=adapter_name)

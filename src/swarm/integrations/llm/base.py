from __future__ import annotations

import abc
from typing import Any, Dict, Optional

from swarm.utils.response import ModelResponse


class BaseLLMService(abc.ABC):
    is_loaded: bool
    model_info: Optional[Dict[str, Any]]

    @abc.abstractmethod
    def load_model(self) -> None:
        """Load the model (or verify remote availability) and set is_loaded=True."""

    @abc.abstractmethod
    def unload_model(self) -> None:
        """Release any resources held by the backend."""

    @abc.abstractmethod
    def generate_response(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        """Synchronous generation. Backends without sync support may wrap async."""

    @abc.abstractmethod
    async def generate_async(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        """Asynchronous generation. Preferred call path for the API/agents."""

    @abc.abstractmethod
    async def ping(self) -> bool:
        """Lightweight healthcheck used by /health endpoint.

        Should return True if the backend can serve a request right now,
        False otherwise. Must not raise.
        """


class NoOpLLMService(BaseLLMService):
    def __init__(self) -> None:
        self.is_loaded = True
        self.model_info = {"backend": "noop"}

    def load_model(self) -> None:
        return None

    def unload_model(self) -> None:
        return None

    def generate_response(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        raise NotImplementedError("NoOpLLMService does not generate responses; use the hosted ChatModel instead.")

    async def generate_async(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        raise NotImplementedError("NoOpLLMService does not generate responses; use the hosted ChatModel instead.")

    async def ping(self) -> bool:
        return True

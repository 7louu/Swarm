from __future__ import annotations

import abc
from typing import Any, Dict, Optional

from swarm.utils.response import ModelResponse


class BaseLLMService(abc.ABC):
    is_loaded: bool = False
    model_info: Optional[Dict[str, Any]] = None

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
        """Optional synchronous generation."""
        raise NotImplementedError(f"{type(self).__name__} does not implement synchronous generation.")

    async def generate_async(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        """Optional asynchronous generation."""
        raise NotImplementedError(f"{type(self).__name__} does not implement asynchronous generation.")

    @abc.abstractmethod
    async def ping(self) -> bool:
        """Lightweight healthcheck used by /health. Must not raise."""

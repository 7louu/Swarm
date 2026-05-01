from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional

from swarm.integrations.llm.base import BaseLLMService
from swarm.integrations.llm.config import LLMIntegrationConfig

_PING_TIMEOUT_SECONDS = 5.0


class GroqLLMService(BaseLLMService):
    def __init__(self, config: LLMIntegrationConfig) -> None:
        self.config: LLMIntegrationConfig = config
        self.is_loaded: bool = True
        self.model_info: Optional[Dict[str, Any]] = {
            "backend": "groq",
            "agent_model": config.groq_agent_model,
            "supervisor_model": config.groq_supervisor_model,
        }

    async def ping(self) -> bool:
        api_key = self.config.groq_api_key
        if not api_key:
            logging.warning("Groq health probe: SWARM_GROQ_API_KEY is not set")
            return False

        try:
            from groq import AsyncGroq
        except ImportError:
            logging.exception("Groq health probe: 'groq' package is not installed")
            return False

        client = AsyncGroq(api_key=api_key)
        try:
            await asyncio.wait_for(client.models.list(), timeout=_PING_TIMEOUT_SECONDS)
            return True
        except asyncio.TimeoutError:
            logging.warning("Groq health probe: timed out after %.1fs", _PING_TIMEOUT_SECONDS)
            return False
        except Exception as exc:
            logging.warning(
                "Groq health probe failed: %s: %s",
                type(exc).__name__,
                str(exc),
            )
            return False
        finally:
            close = getattr(client, "close", None)
            if close is not None:
                try:
                    await close()
                except Exception:
                    pass

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from typing import Any, Dict, Optional

import httpx

from swarm.integrations.llm.base import BaseLLMService
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.service import LLMService
from swarm.utils.exceptions import GenerationError, ModelNotLoadedError
from swarm.utils.response import ModelResponse

logger = logging.getLogger(__name__)


class OllamaLLMService(BaseLLMService):
    def __init__(self, config: LLMIntegrationConfig) -> None:
        self.config = config
        self.is_loaded: bool = False
        self.model_info: Optional[Dict[str, Any]] = None
        self._semaphore = asyncio.Semaphore(1)
        self._chat_url = f"{config.ollama_base_url.rstrip('/')}/chat/completions"
        # Tags endpoint is on the native API root
        self._tags_url = config.ollama_base_url.rstrip("/").removesuffix("/v1") + "/api/tags"

    def load_model(self) -> None:
        try:
            response = httpx.get(self._tags_url, timeout=self.config.ollama_timeout)
            response.raise_for_status()
            payload = response.json()
            available = {entry.get("name") for entry in payload.get("models", [])}
            if self.config.ollama_model not in available:
                logger.warning(
                    "Ollama model %s not found locally; available=%s. Run `ollama pull %s` if generation fails.",
                    self.config.ollama_model,
                    sorted(m for m in available if m),
                    self.config.ollama_model,
                )
        except Exception as exc:
            logger.warning("Ollama tags probe failed (%s); proceeding optimistically.", exc)

        self.is_loaded = True
        self.model_info = {
            "model_name": self.config.ollama_model,
            "backend": "ollama",
            "base_url": self.config.ollama_base_url,
        }

    def unload_model(self) -> None:
        self.is_loaded = False
        self.model_info = None

    def generate_response(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        if not self.is_loaded:
            self.load_model()

        if adapter_name is not None:
            logger.warning(
                "OllamaLLMService received adapter_name=%s; ignoring (adapters not supported on this backend).",
                adapter_name,
            )

        payload = self._build_payload(message, chat_history, system_prompt, tools, temperature)

        start = time.time()
        try:
            with httpx.Client(timeout=self.config.ollama_timeout) as client:
                response = client.post(self._chat_url, json=payload)
                if not response.is_success:
                    logger.error(
                        "Ollama returned %s: %s",
                        response.status_code,
                        response.text[:500],
                    )
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise GenerationError(f"Ollama request failed: {exc}") from exc

        return self._parse_response(response.json(), generation_time=time.time() - start)

    async def generate_async(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        if not self.is_loaded:
            await asyncio.to_thread(self.load_model)

        if adapter_name is not None:
            logger.warning(
                "OllamaLLMService received adapter_name=%s; ignoring (adapters not supported on this backend).",
                adapter_name,
            )

        payload = self._build_payload(message, chat_history, system_prompt, tools, temperature)

        async with self._semaphore:
            start = time.time()
            try:
                async with httpx.AsyncClient(timeout=self.config.ollama_timeout) as client:
                    response = await client.post(self._chat_url, json=payload)
                    if not response.is_success:
                        logger.error(
                            "Ollama returned %s: %s",
                            response.status_code,
                            response.text[:500],
                        )
                    response.raise_for_status()
            except httpx.HTTPError as exc:
                raise GenerationError(f"Ollama request failed: {exc}") from exc

        return self._parse_response(response.json(), generation_time=time.time() - start)

    async def ping(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(self._tags_url)
                return response.status_code == 200
        except Exception:
            return False

    def _build_payload(
        self,
        message: str,
        chat_history: Optional[list],
        system_prompt: Optional[str],
        tools: Optional[list[dict]],
        temperature: Optional[float],
    ) -> dict:
        messages: list[dict] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if chat_history:
            messages.extend(chat_history)
        messages.append({"role": "user", "content": message})

        payload: dict[str, Any] = {
            "model": self.config.ollama_model,
            "messages": messages,
            "temperature": temperature if temperature is not None else self.config.temperature,
            "max_tokens": self.config.max_new_tokens,
            # Cap the context window so Ollama never allocates more KV-cache
            # than the GPU can hold. Prevents GGML_ASSERT mem_buffer errors.
            "num_ctx": self.config.ollama_num_ctx,
            # Disable qwen3-style chain-of-thought output.
            "think": False,
        }
        if tools:
            payload["tools"] = tools
        return payload

    @staticmethod
    def _parse_response(body: dict, *, generation_time: float) -> ModelResponse:
        if not body.get("choices"):
            raise GenerationError("Ollama response missing 'choices'.")

        choice = body["choices"][0]
        message = choice.get("message", {})
        raw_content = message.get("content") or ""
        # Strip qwen3 / DeepSeek-R1 style chain-of-thought blocks. They are
        # internal reasoning, never user-facing. Without this they leak into
        # the chat UI as raw markup or eat the entire response budget.
        raw_content = OllamaLLMService._strip_think_blocks(raw_content)
        finish_reason = choice.get("finish_reason") or "stop"

        tool_calls = OllamaLLMService._extract_tool_calls(message, raw_content)
        if tool_calls:
            # When tool calls were embedded as <tool_call> XML in the content
            # _parse_tool_calls already stripped them; the OpenAI path leaves
            # content untouched. Either way, content is the visible text.
            content, _ = LLMService._parse_tool_calls(raw_content)
            finish_reason = "tool_calls"
        else:
            content = raw_content

        usage = body.get("usage") or {}
        return ModelResponse(
            content=content,
            model_name=body.get("model", "ollama"),
            generation_time_seconds=generation_time,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
            finish_reason=finish_reason,
            created_at=time.time(),
            tool_calls=tool_calls,
        )

    @staticmethod
    def _strip_think_blocks(content: str) -> str:
        if not content or "<think>" not in content:
            return content

        cleaned = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
        # Drop a trailing unclosed <think> ... block.
        cleaned = re.sub(r"<think>.*$", "", cleaned, flags=re.DOTALL)
        return cleaned.strip()

    @staticmethod
    def _extract_tool_calls(message: dict, raw_content: str) -> list[dict]:
        openai_calls = message.get("tool_calls") or []
        parsed: list[dict] = []
        for call in openai_calls:
            try:
                fn = call.get("function") or {}
                args_raw = fn.get("arguments", "{}")
                args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
                parsed.append(
                    {
                        "name": fn["name"],
                        "args": args,
                        "id": call.get("id") or str(uuid.uuid4()),
                    }
                )
            except (KeyError, json.JSONDecodeError) as exc:
                logger.warning("Failed to parse Ollama tool_call entry: %s", exc)

        if parsed:
            return parsed

        # XML fallback for models that don't emit OpenAI-format tool_calls.
        _, xml_calls = LLMService._parse_tool_calls(raw_content)
        return xml_calls

    # Force ModelNotLoadedError parity with LLMService for any hypothetical sync caller
    # that bypasses load_model() (kept for symmetry; current paths auto-load).
    def _require_loaded(self) -> None:
        if not self.is_loaded:
            raise ModelNotLoadedError("OllamaLLMService is not initialized.")

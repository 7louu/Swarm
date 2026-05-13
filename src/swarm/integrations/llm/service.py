import asyncio
import json
import logging
import re
import threading
import time
import uuid
from typing import Any, Dict, Optional

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from swarm.finetuning.adapter_manager import AdapterManager
from swarm.integrations.llm.base import BaseLLMService
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.quantization import (
    factory_quantization_config,
)
from swarm.utils.exceptions import (
    GenerationError,
    ModelNotLoadedError,
    QuantizationError,
)
from swarm.utils.response import ModelResponse


class LLMService(BaseLLMService):
    def __init__(
        self,
        config: LLMIntegrationConfig,
        adapter_output_save_path: Optional[str] = None,
    ):
        self.config = config
        self.model = None
        self.tokenizer = None
        self.is_loaded: bool = False
        self.model_info: Optional[Dict[str, Any]] = None
        self.adapter_manager: Optional[AdapterManager] = None
        self.adapter_output_save_path: Optional[str] = adapter_output_save_path
        self._load_lock = threading.Lock()

    def load_model(self) -> None:
        quantization_config = factory_quantization_config(self.config.quantization_type)

        if quantization_config is None:
            raise QuantizationError(f"Unsupported quantization type: {self.config.quantization_type}")

        logging.info(f"Loading model {self.config.model_name} with quantization {quantization_config}")

        model = AutoModelForCausalLM.from_pretrained(
            self.config.model_name,
            quantization_config=quantization_config,
            device_map=self.config.device,
            dtype=torch.float16,
            low_cpu_mem_usage=True,
        )  # nosec B615

        tokenizer = AutoTokenizer.from_pretrained(self.config.model_name)  # nosec B615

        self.model = model
        self.tokenizer = tokenizer
        self.is_loaded = True
        self.model_info = {
            "model_name": self.config.model_name,
            "quantization": quantization_config.__dict__ if quantization_config else None,
            "device": self.config.device,
        }

        logging.info(f"  - CUDA available: {torch.cuda.is_available()}")
        if torch.cuda.is_available():
            logging.info(f"  - VRAM Allocated: {torch.cuda.memory_allocated(0) / (1024**3):.2f} GB")
            logging.info(f"  - VRAM Cached: {torch.cuda.memory_reserved(0) / (1024**3):.2f} GB")

    def unload_model(self) -> None:
        if self.model:
            del self.model
            self.model = None
        if self.tokenizer:
            del self.tokenizer
            self.tokenizer = None
        self.is_loaded = False
        self.model_info = None
        torch.cuda.empty_cache()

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
            with self._load_lock:
                if not self.is_loaded:
                    self.load_model()

        if self.model is None or self.tokenizer is None:
            raise ModelNotLoadedError("Model or tokenizer failed to load.")

        history = chat_history or []
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages += history + [{"role": "user", "content": message}]

        template_kwargs = {"tokenize": False, "add_generation_prompt": True}
        if tools:
            template_kwargs["tools"] = tools

        text = self.tokenizer.apply_chat_template(messages, **template_kwargs)

        model_inputs = self.tokenizer([text], return_tensors="pt").to(self.config.device)

        if adapter_name is None:
            generation_model = self.model

        elif self.adapter_manager is None:
            logging.info("No active model found, initializing Adapter Manager")
            self.adapter_manager = AdapterManager(
                adapter_output_save_path=self.adapter_output_save_path,
                base_model=self.model,
            )
            try:
                self.adapter_manager.load_adapter(adapter_name)
                generation_model = self.adapter_manager.active_model
            except FileNotFoundError:
                logging.warning("Adapter '%s' not found, falling back to base model.", adapter_name)
                generation_model = self.model

        elif self.adapter_manager is not None and adapter_name not in self.adapter_manager.list_available_adapters():
            logging.info("Adapter is not available, using base model for generation.")
            generation_model = self.model

        elif self.adapter_manager is not None and adapter_name in self.adapter_manager.list_active_adapters():
            logging.info(f"Using active adapter {adapter_name} for generation.")
            generation_model = self.adapter_manager.active_model

        else:
            logging.info(f"Adapter {adapter_name} is not active ... Hot-Swapping adapter for generation.")
            self.adapter_manager.hot_swap_adapter(adapter_name)
            generation_model = self.adapter_manager.active_model

        gen_start = time.time()

        generated_ids = generation_model.generate(
            model_inputs.input_ids,
            max_new_tokens=self.config.max_new_tokens,
            max_length=self.config.max_length,
            do_sample=self.config.do_sample,
            temperature=temperature if temperature is not None else self.config.temperature,
            top_k=self.config.top_k,
            top_p=self.config.top_p,
        )

        if generated_ids is None:
            raise GenerationError("Model generation failed, no output generated.")

        gen_time = time.time() - gen_start

        generated_ids = [
            output_ids[len(input_ids) :] for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
        ]

        raw_output = self.tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]

        content, tool_calls = self._parse_tool_calls(raw_output)

        return ModelResponse(
            content=content,
            model_name=self.config.model_name,
            generation_time_seconds=gen_time,
            input_tokens=model_inputs.input_ids.shape[1],
            output_tokens=generated_ids[0].shape[0],
            finish_reason="tool_calls" if tool_calls else "stop",
            created_at=time.time(),
            tool_calls=tool_calls,
        )

    @staticmethod
    def _parse_tool_calls(raw_output: str) -> tuple[str, list[dict]]:
        tool_calls = []
        pattern = re.compile(r"<tool_call>\s*(.*?)\s*</tool_call>", re.DOTALL)

        for match in pattern.finditer(raw_output):
            try:
                parsed = json.loads(match.group(1))
                tool_calls.append(
                    {
                        "name": parsed["name"],
                        "args": parsed.get("arguments", {}),
                        "id": str(uuid.uuid4()),
                    }
                )
            except (json.JSONDecodeError, KeyError) as e:
                logging.warning(f"Failed to parse tool call block: {e}")

        content = pattern.sub("", raw_output).strip()
        return content, tool_calls

    async def generate_async(
        self,
        message: str,
        chat_history: list = None,
        system_prompt: str = None,
        adapter_name: Optional[str] = None,
        tools: Optional[list[dict]] = None,
        temperature: Optional[float] = None,
    ) -> ModelResponse:
        return await asyncio.to_thread(
            self.generate_response, message, chat_history, system_prompt, adapter_name, tools, temperature
        )

    async def ping(self) -> bool:
        return self.is_loaded

import time
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.quantization import factory_quantization_config, QuantizationType
from swarm.utils.response import ModelResponse
from swarm.utils.exceptions import ModelNotLoadedError, GenerationError, QuantizationError
from transformers import AutoModelForCausalLM, AutoTokenizer
from typing import Optional, Dict, Any
import torch
import logging
import asyncio

class LLMService():
    def __init__(self, config: LLMIntegrationConfig):
        self.config = config
        self.model = None
        self.tokenizer = None
        self.is_loaded: bool = False
        self.model_info: Optional[Dict[str, Any]] = None

    def load_model(self) -> None:
        quantization_config = factory_quantization_config(QuantizationType.INT8)

        if quantization_config is None:
            raise QuantizationError(f"Unsupported quantization type: {self.config.quantization}")

        logging.info(f"Loading model {self.config.model_name} with quantization {quantization_config}")

        model = AutoModelForCausalLM.from_pretrained(
            self.config.model_name,
            quantization_config=quantization_config,
            device_map=self.config.device,
            dtype=torch.float16
        )

        tokenizer = AutoTokenizer.from_pretrained(
            self.config.model_name
        )

        self.model = model
        self.tokenizer = tokenizer
        self.is_loaded = True
        self.model_info = {
            "model_name": self.config.model_name,
            "quantization": quantization_config.__dict__ if quantization_config else None,
            "device": self.config.device
        }

        logging.info(f"  - CUDA available: {torch.cuda.is_available()}")
        if torch.cuda.is_available():
            logging.info(f"  - VRAM Allocated: {torch.cuda.memory_allocated(0) / (1024 ** 3):.2f} GB")
            logging.info(f"  - VRAM Cached: {torch.cuda.memory_reserved(0) / (1024 ** 3):.2f} GB")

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

    def generate_response(self, message: str, chat_history: list = None, system_prompt: str = None) -> ModelResponse:

        if not self.is_loaded:
            self.load_model()

        if self.model is None or self.tokenizer is None:
            raise ModelNotLoadedError("Model or tokenizer failed to load.")

        history = chat_history or []
        messages = [
            {
                "role": "system",
                "content": system_prompt or self.config.system_prompt
            }
        ] + history + [
            {"role": "user", "content": message}
        ]

        text = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )


        model_inputs = self.tokenizer(
            [text],
            return_tensors="pt"
        ).to(self.config.device)

        gen_start = time.time()

        generated_ids = self.model.generate(
            model_inputs.input_ids,
            max_new_tokens=self.config.max_new_tokens,
            max_length=self.config.max_length,
            do_sample=self.config.do_sample,
            temperature=self.config.temperature,
            top_k=self.config.top_k,
            top_p=self.config.top_p
        )

        if generated_ids is None:
            raise GenerationError("Model generation failed, no output generated.")

        gen_time = time.time() - gen_start

        generated_ids = [
            output_ids[len(input_ids):]
            for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
        ]

        response = self.tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]

        return ModelResponse(
            content=response,
            model_name=self.config.model_name,
            generation_time_seconds=gen_time,
            input_tokens=model_inputs.input_ids.shape[1],
            output_tokens=generated_ids[0].shape[0],
            finish_reason="stop",
            created_at=time.time()
        )

    async def generate_async(self, message: str, chat_history: list = None, system_prompt: str = None) -> ModelResponse:
        return await asyncio.to_thread(self.generate_response, message, chat_history, system_prompt)
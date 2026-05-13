import logging
from typing import Optional

from swarm.integrations.llm.base import BaseLLMService
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.groq_service import GroqLLMService


def make_llm_service(
    config: LLMIntegrationConfig,
    adapter_output_save_path: Optional[str] = None,
) -> BaseLLMService:
    backend = config.local_llm_backend

    if backend == "fake":
        from swarm.integrations.llm.fake_chat_model import FakeLLMService

        logging.info("LLM backend: fake for testing")
        return FakeLLMService()

    if backend == "transformers":
        from swarm.integrations.llm.service import LLMService

        logging.info("LLM backend: transformers (model=%s)", config.model_name)
        return LLMService(config=config, adapter_output_save_path=adapter_output_save_path)

    if backend == "ollama":
        from swarm.integrations.llm.ollama_service import OllamaLLMService

        if adapter_output_save_path is not None:
            logging.warning(
                "adapter_output_save_path was provided but Ollama backend does not support adapters; ignoring."
            )
        logging.info(
            "LLM backend: ollama (model=%s, base_url=%s)",
            config.ollama_model,
            config.ollama_base_url,
        )
        return OllamaLLMService(config=config)

    if backend == "groq":
        if adapter_output_save_path is not None:
            logging.warning(
                "adapter_output_save_path was provided but Groq backend does not support adapters; ignoring."
            )
        logging.info(
            "LLM backend: groq (agent_model=%s, supervisor_model=%s)",
            config.groq_agent_model,
            config.groq_supervisor_model,
        )
        return GroqLLMService(config=config)

    raise ValueError(
        f"Unknown SWARM_LOCAL_LLM_BACKEND value: {backend!r}. Expected 'transformers', 'ollama', 'groq', or 'fake'."
    )

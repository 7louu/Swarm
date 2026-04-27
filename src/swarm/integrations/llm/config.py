from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from swarm.integrations.llm.quantization import QuantizationType


class LLMIntegrationConfig(BaseSettings):
    model_name: str = "Qwen/Qwen2.5-3B-Instruct"
    quantization_type: QuantizationType = QuantizationType.INT4
    max_new_tokens: int = 1024
    max_length: int = 2048
    temperature: float = 0.7
    top_k: int = 50
    top_p: float = 0.95
    do_sample: bool = True
    device: str = "cuda:0"

    local_llm_backend: Literal["transformers", "ollama"] = Field(validation_alias="SWARM_LOCAL_LLM_BACKEND")
    ollama_base_url: str = Field(validation_alias="SWARM_OLLAMA_BASE_URL")
    ollama_model: str = Field(validation_alias="SWARM_OLLAMA_MODEL")
    ollama_timeout: int = Field(validation_alias="SWARM_OLLAMA_TIMEOUT")

    model_config = SettingsConfigDict(extra="ignore", env_file=".env", env_file_encoding="utf-8", populate_by_name=True)


class OpenRouterConfig(BaseSettings):
    openrouter_api_key: str = Field(validation_alias="SWARM_OPENROUTER_API_KEY")
    openrouter_model: str = Field(validation_alias="SWARM_OPENROUTER_MODEL")
    openrouter_base_url: str = Field(validation_alias="SWARM_OPENROUTER_BASE_URL")
    openrouter_timeout: int = 30

    model_config = SettingsConfigDict(extra="ignore", env_file=".env", env_file_encoding="utf-8", populate_by_name=True)

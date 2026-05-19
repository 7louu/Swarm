from typing import Literal, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

try:
    # torch is only available in GPU environments no need to install it in CI since it won't be used.
    from swarm.integrations.llm.quantization import QuantizationType
except ImportError:
    from enum import Enum

    class QuantizationType(Enum):  # type: ignore[no-redef]
        NONE = "none"
        INT8 = "int8"
        INT4 = "int4"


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

    local_llm_backend: Literal["transformers", "ollama", "groq", "fake"] = Field(
        default="groq", validation_alias="SWARM_LOCAL_LLM_BACKEND"
    )
    ollama_base_url: str = Field(default="http://localhost:11434/v1", validation_alias="SWARM_OLLAMA_BASE_URL")
    ollama_model: str = Field(default="qwen3:4b", validation_alias="SWARM_OLLAMA_MODEL")
    ollama_timeout: int = Field(default=60, validation_alias="SWARM_OLLAMA_TIMEOUT")
    ollama_num_ctx: int = Field(default=4096, validation_alias="SWARM_OLLAMA_NUM_CTX")

    groq_api_key: Optional[str] = Field(default=None, validation_alias="SWARM_GROQ_API_KEY")
    groq_agent_model: str = Field(validation_alias="SWARM_GROQ_AGENT_MODEL")
    groq_supervisor_model: str = Field(validation_alias="SWARM_GROQ_SUPERVISOR_MODEL")
    groq_temperature: float = Field(validation_alias="SWARM_GROQ_TEMPERATURE")
    groq_max_tokens: int = Field(validation_alias="SWARM_GROQ_MAX_TOKENS")
    groq_request_timeout: float = Field(validation_alias="SWARM_GROQ_REQUEST_TIMEOUT")

    # PR 3 (M10c/M10d): outer asyncio.wait_for guards around in-graph LLM
    # and tool calls. These are independent of the per-backend HTTP timeout
    # (e.g. groq_request_timeout) and exist so a hung specialist or supervisor
    # always surrenders control to the orchestrator.
    agent_llm_timeout_seconds: float = Field(default=60.0, validation_alias="SWARM_LLM_TIMEOUT_SECONDS")
    agent_tool_timeout_seconds: float = Field(default=30.0, validation_alias="SWARM_TOOL_TIMEOUT_SECONDS")

    model_config = SettingsConfigDict(extra="ignore", env_file=".env", env_file_encoding="utf-8", populate_by_name=True)


class OpenRouterConfig(BaseSettings):
    openrouter_api_key: str = Field(validation_alias="SWARM_OPENROUTER_API_KEY")
    openrouter_model: str = Field(validation_alias="SWARM_OPENROUTER_MODEL")
    openrouter_base_url: str = Field(validation_alias="SWARM_OPENROUTER_BASE_URL")
    openrouter_timeout: int = Field(default=30, validation_alias="SWARM_OPENROUTER_TIMEOUT")

    model_config = SettingsConfigDict(extra="ignore", env_file=".env", env_file_encoding="utf-8", populate_by_name=True)


class LangSmithConfig(BaseSettings):
    tracing_enabled: bool = Field(default=False, validation_alias="LANGSMITH_TRACING_V2")
    api_key: Optional[str] = Field(default=None, validation_alias="LANGSMITH_API_KEY")
    project: str = Field(default="Swarm", validation_alias="LANGSMITH_PROJECT")
    endpoint: Optional[str] = Field(default=None, validation_alias="LANGSMITH_ENDPOINT")

    model_config = SettingsConfigDict(extra="ignore", env_file=".env", env_file_encoding="utf-8", populate_by_name=True)

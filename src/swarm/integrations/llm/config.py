from pydantic_settings import BaseSettings
from swarm.integrations.llm.quantization import QuantizationType

class LLMIntegrationConfig(BaseSettings):
    model_name: str = "Qwen/Qwen2.5-3B-Instruct"
    quantization_type: QuantizationType = QuantizationType.INT8
    max_new_tokens: int = 1024
    max_length: int = 2048
    temperature: float = 0.7
    top_k: int = 50
    top_p: float = 0.95
    do_sample: bool = True
    device: str = "cuda:0"
    system_prompt: str = "You are a helpful assistant that helps people find information."
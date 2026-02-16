from pydantic_settings import BaseSettings

class FineTuningConfig(BaseSettings):
    model_name: str
    adapter_version: str
    adapter_output_save_path: str
    dataset_path: str
    lora_rank: int
    lora_alpha: int
    lora_dropout: float
    lora_target_modules: list[str]
    learning_rate: float
    batch_size: int
    gradient_accumulation_steps: int
    warmup_ratio: float

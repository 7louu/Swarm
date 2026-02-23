from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class AdapterPathEnv(BaseSettings):
    adapter_path: str = Field(validation_alias="ADAPTER_OUTPUT_SAVE_PATH")

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_file_encoding="utf-8"
    )

class FineTuningConfig(BaseSettings):
    model_name: str
    adapter_version: str
    adapter_output_save_path: str = AdapterPathEnv().adapter_path
    dataset_path: str
    lora_rank: int = 8
    lora_alpha: int = 16
    lora_dropout: float = 0.05
    lora_target_modules: list[str] = ["q_proj", "v_proj", "k_proj", "o_proj"]
    learning_rate: float = 2e-4
    num_train_epochs: int = 4
    batch_size: int = 1
    gradient_accumulation_steps: int = 8
    warmup_steps: float = 0.03


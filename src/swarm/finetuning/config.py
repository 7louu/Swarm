from pydantic_settings import BaseSettings, SettingsConfigDict

class FineTuningConfig(BaseSettings):
    model_name: str
    adapter_version: str
    adapter_output_save_path: str
    dataset_path: str
    lora_rank: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    lora_target_modules: list[str] = ["q_proj", "v_proj", "k_proj", "o_proj"]
    learning_rate: float = 2e-4
    num_train_epochs: int = 4
    batch_size: int = 4
    gradient_accumulation_steps: int = 4
    warmup_ratio: float = 0.03

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

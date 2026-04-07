import logging
import os

from peft import PeftModel
from transformers import PreTrainedModel


class AdapterManager:
    def __init__(
        self,
        adapter_output_save_path: str,
        base_model: PreTrainedModel,
        active_model: PeftModel | None = None,
    ):
        self.base_model = base_model
        self.adapter_output_save_path = adapter_output_save_path
        self.active_model = active_model

    def list_available_adapters(self) -> list[str]:
        if os.path.exists(self.adapter_output_save_path):
            adapters_directory_names = [
                directory
                for directory in os.listdir(self.adapter_output_save_path)
                if os.path.isdir(os.path.join(self.adapter_output_save_path, directory))
            ]

            available_adapters = []
            for entry in adapters_directory_names:
                if len(os.listdir(os.path.join(self.adapter_output_save_path, entry))) < 2:
                    logging.warning(
                        f"Adapter {entry} is missing files, "
                        "please check if adapter contains both config and model files."
                    )
                else:
                    available_adapters.append(entry)
            return available_adapters
        return []

    def check_available_adapter(self, adapter_name: str) -> bool:
        available_adapters = self.list_available_adapters()
        return adapter_name in available_adapters

    def load_adapter(self, adapter_name: str) -> PeftModel:
        if self.check_available_adapter(adapter_name):
            adapter_path = os.path.join(self.adapter_output_save_path, adapter_name)
            peft_model = PeftModel.from_pretrained(self.base_model, adapter_path, adapter_name=adapter_name)
            self.active_model = peft_model
            return peft_model

        raise FileNotFoundError(
            f"Adapter {adapter_name} not found in {self.adapter_output_save_path}. "
            f"Available adapters: {self.list_available_adapters()}"
        )

    def unload_adapter(self, adapter_name: str) -> None:
        if self.active_model is None:
            logging.warning("No active PeftModel, use load_adapter() first.")
            return
        self.active_model.delete_adapter(adapter_name)

    def hot_swap_adapter(self, new_adapter_name: str) -> None:
        if self.active_model is None:
            logging.warning("No active PeftModel, use load_adapter() first.")
            return

        loaded = self.list_loaded_adapters()
        if new_adapter_name in loaded:
            self.active_model.set_adapter(new_adapter_name)
        else:
            adapter_path = os.path.join(self.adapter_output_save_path, new_adapter_name)
            self.active_model.load_adapter(adapter_path, new_adapter_name)
            self.active_model.set_adapter(new_adapter_name)

    def list_loaded_adapters(self) -> list[str]:
        if self.active_model is not None:
            return list(self.active_model.peft_config.keys())
        return []

    def list_active_adapters(self) -> list[str]:
        if self.active_model is not None:
            return self.active_model.active_adapters
        return []

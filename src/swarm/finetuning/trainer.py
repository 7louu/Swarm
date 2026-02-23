from swarm.integrations.llm.service import LLMService
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.finetuning.config import FineTuningConfig
from swarm.finetuning.dataset import DatasetHandler
from peft import LoraConfig, prepare_model_for_kbit_training, get_peft_model
from transformers import TrainingArguments, AutoTokenizer
from trl import SFTTrainer
import os
import logging

class Trainer():
    def __init__(self, llm_config: LLMIntegrationConfig, finetuning_config: FineTuningConfig):
        self.llm_config = llm_config
        self.finetuning_config = finetuning_config

    def train(self):
        try:
            logging.info("Starting training ...")
            llm_service = LLMService(self.llm_config)
            llm_service.load_model()
            prepared_model = prepare_model_for_kbit_training(llm_service.model)

            lora_config = LoraConfig(
                r = self.finetuning_config.lora_rank,
                lora_alpha = self.finetuning_config.lora_alpha,
                lora_dropout = self.finetuning_config.lora_dropout,
                target_modules = self.finetuning_config.lora_target_modules,
                task_type="CAUSAL_LM"
            )

            training_arguments = TrainingArguments(
                output_dir = self.finetuning_config.adapter_output_save_path,
                num_train_epochs = self.finetuning_config.num_train_epochs,
                per_device_train_batch_size = self.finetuning_config.batch_size,
                gradient_accumulation_steps = self.finetuning_config.gradient_accumulation_steps,
                learning_rate = self.finetuning_config.learning_rate,
                warmup_steps = self.finetuning_config.warmup_steps,
                eval_strategy="epoch",
                gradient_checkpointing=True,
                optim="adamw_8bit"
            )

            peft_model = get_peft_model(prepared_model, lora_config)

            train_path = os.path.join(self.finetuning_config.dataset_path, "train.jsonl")
            test_path = os.path.join(self.finetuning_config.dataset_path, "test.jsonl")

            train_handler = DatasetHandler(train_path)
            test_handler = DatasetHandler(test_path)

            train_dataset = train_handler.load_dataset()
            eval_dataset = test_handler.load_dataset()

            trainer = SFTTrainer(
                model = peft_model,
                train_dataset = train_dataset,
                eval_dataset = eval_dataset,
                processing_class = AutoTokenizer.from_pretrained(self.llm_config.model_name),
                args = training_arguments
            )

            trainer.train()

            save_path = os.path.join(self.finetuning_config.adapter_output_save_path, self.finetuning_config.adapter_version)

            peft_model.save_pretrained(save_path)
            logging.info(f"Model saved to {save_path}")
            #save the finetuning config alongside the adapter
            with open(os.path.join(save_path, "finetuning_config.json"), "w") as f:
                f.write(self.finetuning_config.model_dump_json())

        except Exception as e:
            logging.error(f"An error occurred during training: {e}")





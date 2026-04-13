import logging

from swarm.finetuning.config import FineTuningConfig
from swarm.finetuning.trainer import Trainer
from swarm.integrations.llm.config import LLMIntegrationConfig


def main():
    try:
        llm_config = LLMIntegrationConfig()
        finetuning_config = FineTuningConfig(
            model_name=llm_config.model_name,
            adapter_version="v3",
            dataset_path="src/swarm/finetuning/datasets/sales",
        )
        trainer = Trainer(llm_config, finetuning_config)
        trainer.train()

    except Exception as e:
        logging.error(f"An error occurred: {e}")


if __name__ == "__main__":
    main()

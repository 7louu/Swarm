import logging
from typing import Optional

import typer


def finetune(
    dataset: str = typer.Option(
        ...,
        help="Path to dataset directory (e.g. src/swarm/finetuning/datasets/sales).",
    ),
    adapter_version: str = typer.Option(..., "--adapter-version", help="Adapter version tag (e.g. v4)."),
    epochs: Optional[int] = typer.Option(None, help="Number of training epochs."),
    lr: Optional[float] = typer.Option(None, help="Learning rate."),
    batch_size: Optional[int] = typer.Option(None, "--batch-size", help="Per-device train batch size."),
) -> None:
    """Fine-tune the LLM with a LoRA adapter."""
    from swarm.finetuning.config import FineTuningConfig
    from swarm.finetuning.trainer import Trainer
    from swarm.integrations.llm.config import LLMIntegrationConfig

    logging.basicConfig(level=logging.INFO)

    llm_config = LLMIntegrationConfig()

    overrides: dict = {}
    if epochs is not None:
        overrides["num_train_epochs"] = epochs
    if lr is not None:
        overrides["learning_rate"] = lr
    if batch_size is not None:
        overrides["batch_size"] = batch_size

    finetuning_config = FineTuningConfig(
        model_name=llm_config.model_name,
        adapter_version=adapter_version,
        dataset_path=dataset,
        **overrides,
    )

    trainer = Trainer(llm_config, finetuning_config)
    trainer.train()

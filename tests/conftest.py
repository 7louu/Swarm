from unittest.mock import MagicMock

import pytest
import torch

from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.service import LLMService

ADAPTER_PATH = "src/swarm/finetuning/adapters"


@pytest.fixture(scope="module")
def llm_service():
    """Load a real model once for the entire module. Requires GPU."""
    config = LLMIntegrationConfig()
    service = LLMService(config, adapter_output_save_path=ADAPTER_PATH)
    service.load_model()
    yield service
    service.unload_model()


@pytest.fixture
def mock_service():
    """LLMService with mocked model and tokenizer. No GPU required."""
    config = LLMIntegrationConfig()
    service = LLMService(config, adapter_output_save_path=ADAPTER_PATH)

    mock_tokenizer = MagicMock()
    mock_tokenizer.apply_chat_template.return_value = "<formatted>"

    mock_inputs = MagicMock()
    mock_inputs.input_ids = torch.tensor([[1, 2, 3]])
    mock_inputs.to.return_value = mock_inputs
    mock_tokenizer.return_value = mock_inputs

    mock_model = MagicMock()
    mock_model.generate.return_value = torch.tensor([[1, 2, 3, 4, 5, 6]])

    mock_tokenizer.batch_decode.return_value = ["mocked response"]

    service.model = mock_model
    service.tokenizer = mock_tokenizer
    service.is_loaded = True

    return service

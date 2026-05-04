import os

# Test environment defaults — must be set before any swarm imports that trigger
# DatabaseConfig / get_config() validation (e.g. linkedin_credential.py at import time).
os.environ.setdefault("SWARM_DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/testdb")
os.environ.setdefault("SWARM_DB_ENCRYPTION_KEY", "a" * 64)
os.environ.setdefault("SWARM_REDIS_PASSWORD", "testpassword")
os.environ.setdefault("SWARM_OPENROUTER_API_KEY", "test-key")
os.environ.setdefault("SWARM_OPENROUTER_MODEL", "test-model")
os.environ.setdefault("SWARM_OPENROUTER_BASE_URL", "https://test.example.com/api/v1")
os.environ.setdefault("SWARM_JWT_SECRET_KEY", "a" * 32)
os.environ.setdefault("SWARM_JWT_ALGORITHM", "HS256")
os.environ.setdefault("SWARM_JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
os.environ.setdefault("SWARM_AUTH_COOKIE_NAME", "swarm_session")
os.environ.setdefault("SWARM_AUTH_COOKIE_SECURE", "false")
os.environ.setdefault("SWARM_AUTH_COOKIE_SAMESITE", "lax")
os.environ.setdefault("SWARM_AUTH_COOKIE_DOMAIN", "")
os.environ.setdefault("SWARM_AUTH_REQUIRE_EMAIL_VERIFICATION", "false")
os.environ.setdefault("SWARM_GOOGLE_CLIENT_ID", "test-client-id")
os.environ.setdefault("SWARM_GOOGLE_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("SWARM_GOOGLE_REDIRECT_URI", "http://localhost:8000/api/auth/google/callback")
os.environ.setdefault("SWARM_FRONTEND_URL", "http://localhost:3000")
os.environ.setdefault("SWARM_LOCAL_LLM_BACKEND", "transformers")
os.environ.setdefault("SWARM_GROQ_API_KEY", "test-key")
os.environ.setdefault("SWARM_GROQ_AGENT_MODEL", "llama-3.3-70b-versatile")
os.environ.setdefault("SWARM_GROQ_SUPERVISOR_MODEL", "llama-3.1-8b-instant")
os.environ.setdefault("SWARM_GROQ_TEMPERATURE", "0.7")
os.environ.setdefault("SWARM_GROQ_MAX_TOKENS", "1024")
os.environ.setdefault("SWARM_GROQ_REQUEST_TIMEOUT", "30.0")
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
# Belt-and-suspenders: force tracing off regardless of what .env contains.
os.environ["LANGCHAIN_TRACING_V2"] = "false"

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

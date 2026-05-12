import pytest

from swarm.integrations.llm.chat_model_factory import GroqChatModel, make_chat_model
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.fake_chat_model import FakeChatModel


@pytest.mark.unit
def test_fake_backend_returns_fake_chat_model():
    config = LLMIntegrationConfig(local_llm_backend="fake")
    model = make_chat_model("agent", config)
    assert isinstance(model, FakeChatModel)


@pytest.mark.unit
def test_groq_backend_returns_groq_chat_model():
    config = LLMIntegrationConfig(local_llm_backend="groq")
    model = make_chat_model("supervisor", config)
    assert isinstance(model, GroqChatModel)
    assert model.role == "supervisor"


@pytest.mark.unit
def test_transformers_backend_requires_llm_service():
    config = LLMIntegrationConfig(local_llm_backend="transformers")
    with pytest.raises(ValueError, match="llm_service is required"):
        make_chat_model("agent", config, llm_service=None)

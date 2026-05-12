import pytest

from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.factory import make_llm_service
from swarm.integrations.llm.fake_chat_model import FakeLLMService


@pytest.mark.unit
def test_fake_backend_returns_fake_llm_service():
    config = LLMIntegrationConfig(local_llm_backend="fake")
    service = make_llm_service(config)
    assert isinstance(service, FakeLLMService)


@pytest.mark.unit
def test_groq_backend_returns_groq_llm_service():
    from swarm.integrations.llm.groq_service import GroqLLMService

    config = LLMIntegrationConfig(local_llm_backend="groq")
    service = make_llm_service(config)
    assert isinstance(service, GroqLLMService)


@pytest.mark.unit
def test_unknown_backend_raises_value_error():
    config = LLMIntegrationConfig(local_llm_backend="fake")
    config.local_llm_backend = "bogus"
    with pytest.raises(ValueError, match="Unknown SWARM_LOCAL_LLM_BACKEND"):
        make_llm_service(config)

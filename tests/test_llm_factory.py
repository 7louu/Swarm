import pytest

from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.factory import make_llm_service
from swarm.integrations.llm.groq_service import GroqLLMService
from swarm.integrations.llm.ollama_service import OllamaLLMService


def test_factory_returns_transformers_by_default():
    """Default backend (set in conftest) is transformers."""
    from swarm.integrations.llm.service import LLMService

    config = LLMIntegrationConfig(local_llm_backend="transformers")
    service = make_llm_service(config)
    assert isinstance(service, LLMService)


def test_factory_returns_ollama_when_selected():
    config = LLMIntegrationConfig(local_llm_backend="ollama", ollama_model="qwen3:4b")
    service = make_llm_service(config)
    assert isinstance(service, OllamaLLMService)


def test_factory_returns_groq_service_for_groq():
    config = LLMIntegrationConfig(local_llm_backend="groq", groq_api_key="test-key")
    service = make_llm_service(config)
    assert isinstance(service, GroqLLMService)
    assert service.is_loaded is True


def test_factory_unknown_backend_raises():
    """LLMIntegrationConfig is strict via Literal, so the bad value is rejected at config build."""
    with pytest.raises(Exception):
        LLMIntegrationConfig(local_llm_backend="vllm")


def test_factory_passes_adapter_path_only_for_transformers(caplog):
    config = LLMIntegrationConfig(local_llm_backend="ollama")
    with caplog.at_level("WARNING"):
        service = make_llm_service(config, adapter_output_save_path="/some/path")
    assert isinstance(service, OllamaLLMService)
    assert any("adapter_output_save_path" in rec.message for rec in caplog.records)


def test_factory_warns_about_adapter_for_groq(caplog):
    config = LLMIntegrationConfig(local_llm_backend="groq", groq_api_key="test-key")
    with caplog.at_level("WARNING"):
        service = make_llm_service(config, adapter_output_save_path="/some/path")
    assert isinstance(service, GroqLLMService)
    assert any("adapter_output_save_path" in rec.message for rec in caplog.records)

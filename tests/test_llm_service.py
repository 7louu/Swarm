from unittest.mock import MagicMock, patch

import pytest
import torch

from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.quantization import (
    QuantizationType,
    bnb_4bit_config,
    bnb_8bit_config,
    factory_quantization_config,
)
from swarm.integrations.llm.service import LLMService
from swarm.utils.exceptions import GenerationError, ModelNotLoadedError
from swarm.utils.response import ModelResponse

ADAPTER_PATH = "src/swarm/finetuning/adapters"
ADAPTER_NAME = "v3"


# ============================================================
# Integration Tests (real GPU)
# ============================================================


@pytest.mark.gpu
class TestLoadModelIntegration:
    def test_model_is_loaded(self):
        config = LLMIntegrationConfig()
        service = LLMService(config, adapter_output_save_path=ADAPTER_PATH)
        service.load_model()
        try:
            assert service.is_loaded is True
            assert service.model is not None
            assert service.tokenizer is not None
        finally:
            service.unload_model()

    def test_model_info_has_expected_keys(self):
        config = LLMIntegrationConfig()
        service = LLMService(config, adapter_output_save_path=ADAPTER_PATH)
        service.load_model()
        try:
            assert "model_name" in service.model_info
            assert "quantization" in service.model_info
            assert "device" in service.model_info
            assert service.model_info["model_name"] == config.model_name
        finally:
            service.unload_model()

    def test_vram_is_allocated_after_load(self):
        config = LLMIntegrationConfig()
        service = LLMService(config, adapter_output_save_path=ADAPTER_PATH)
        service.load_model()
        try:
            assert torch.cuda.memory_allocated(0) > 0
        finally:
            service.unload_model()


@pytest.mark.gpu
class TestUnloadModelIntegration:
    def test_unload_resets_state(self):
        config = LLMIntegrationConfig()
        service = LLMService(config, adapter_output_save_path=ADAPTER_PATH)
        service.load_model()
        service.unload_model()

        assert service.model is None
        assert service.tokenizer is None
        assert service.is_loaded is False
        assert service.model_info is None

    def test_unload_frees_vram(self):
        config = LLMIntegrationConfig()
        service = LLMService(config, adapter_output_save_path=ADAPTER_PATH)
        service.load_model()
        vram_after_load = torch.cuda.memory_allocated(0)

        service.unload_model()
        vram_after_unload = torch.cuda.memory_allocated(0)

        assert vram_after_unload < vram_after_load


@pytest.mark.gpu
class TestGenerateResponseIntegration:
    def test_returns_model_response(self, llm_service):
        response = llm_service.generate_response("What is 2 + 2?")
        assert isinstance(response, ModelResponse)

    def test_response_content_is_non_empty(self, llm_service):
        response = llm_service.generate_response("What is 2 + 2?")
        assert isinstance(response.content, str)
        assert len(response.content.strip()) > 0

    def test_response_model_name_matches_config(self, llm_service):
        response = llm_service.generate_response("Say hello.")
        assert response.model_name == llm_service.config.model_name

    def test_response_generation_time_is_positive(self, llm_service):
        response = llm_service.generate_response("Say hello.")
        assert response.generation_time_seconds > 0

    def test_response_token_counts_are_positive(self, llm_service):
        response = llm_service.generate_response("Say hello.")
        assert response.input_tokens > 0
        assert response.output_tokens > 0

    def test_response_finish_reason_is_stop(self, llm_service):
        response = llm_service.generate_response("Say hello.")
        assert response.finish_reason == "stop"

    def test_with_system_prompt(self, llm_service):
        response = llm_service.generate_response("What do you do?", system_prompt="You are a helpful assistant.")
        assert isinstance(response, ModelResponse)
        assert len(response.content.strip()) > 0

    def test_with_chat_history(self, llm_service):
        history = [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello, how can I help?"},
        ]
        response = llm_service.generate_response("Tell me a joke.", chat_history=history)
        assert isinstance(response, ModelResponse)
        assert len(response.content.strip()) > 0

    def test_with_system_prompt_and_chat_history(self, llm_service):
        history = [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello!"},
        ]
        response = llm_service.generate_response(
            "What is your name?",
            chat_history=history,
            system_prompt="You are an assistant named Bob.",
        )
        assert isinstance(response, ModelResponse)
        assert len(response.content.strip()) > 0


@pytest.mark.gpu
class TestGenerateWithAdapterIntegration:
    def test_adapter_returns_valid_response(self, llm_service):
        response = llm_service.generate_response("Introduce yourself.", adapter_name=ADAPTER_NAME)
        assert isinstance(response, ModelResponse)
        assert len(response.content.strip()) > 0

    def test_second_call_reuses_adapter(self, llm_service):
        llm_service.generate_response("First call.", adapter_name=ADAPTER_NAME)
        active_before = llm_service.adapter_manager.list_active_adapters()

        llm_service.generate_response("Second call.", adapter_name=ADAPTER_NAME)
        active_after = llm_service.adapter_manager.list_active_adapters()

        assert active_before == active_after

    def test_nonexistent_adapter_falls_back_to_base_model(self, llm_service):
        response = llm_service.generate_response("Say hello.", adapter_name="nonexistent_adapter_xyz")
        assert isinstance(response, ModelResponse)
        assert len(response.content.strip()) > 0


@pytest.mark.gpu
class TestGenerateAsyncIntegration:
    @pytest.mark.asyncio(loop_scope="module")
    async def test_async_returns_model_response(self, llm_service):
        response = await llm_service.generate_async("What is 1 + 1?")
        assert isinstance(response, ModelResponse)
        assert len(response.content.strip()) > 0


# ============================================================
# Logic Tests (mocked, no GPU)
# ============================================================


class TestLLMServiceInit:
    def test_defaults_are_correct(self):
        config = LLMIntegrationConfig()
        service = LLMService(config)
        assert service.is_loaded is False
        assert service.model is None
        assert service.tokenizer is None
        assert service.adapter_manager is None
        assert service.model_info is None

    def test_stores_config(self):
        config = LLMIntegrationConfig()
        service = LLMService(config)
        assert service.config is config

    def test_stores_adapter_output_save_path(self):
        config = LLMIntegrationConfig()
        service = LLMService(config, adapter_output_save_path="/some/path")
        assert service.adapter_output_save_path == "/some/path"

    def test_adapter_output_save_path_defaults_to_none(self):
        config = LLMIntegrationConfig()
        service = LLMService(config)
        assert service.adapter_output_save_path is None


class TestMessageConstruction:
    def test_message_only(self, mock_service):
        mock_service.generate_response("Hello")
        call_args = mock_service.tokenizer.apply_chat_template.call_args[0][0]
        assert call_args == [{"role": "user", "content": "Hello"}]

    def test_with_system_prompt(self, mock_service):
        mock_service.generate_response("Hello", system_prompt="Be helpful.")
        call_args = mock_service.tokenizer.apply_chat_template.call_args[0][0]
        assert call_args == [
            {"role": "system", "content": "Be helpful."},
            {"role": "user", "content": "Hello"},
        ]

    def test_with_chat_history(self, mock_service):
        history = [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hey"},
        ]
        mock_service.generate_response("Hello", chat_history=history)
        call_args = mock_service.tokenizer.apply_chat_template.call_args[0][0]
        assert call_args == [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hey"},
            {"role": "user", "content": "Hello"},
        ]

    def test_with_system_prompt_and_chat_history(self, mock_service):
        history = [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hey"},
        ]
        mock_service.generate_response("Hello", chat_history=history, system_prompt="Be helpful.")
        call_args = mock_service.tokenizer.apply_chat_template.call_args[0][0]
        assert call_args == [
            {"role": "system", "content": "Be helpful."},
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hey"},
            {"role": "user", "content": "Hello"},
        ]


class TestErrorHandling:
    def test_raises_model_not_loaded_when_model_is_none(self):
        config = LLMIntegrationConfig()
        service = LLMService(config)
        service.is_loaded = True
        service.model = None
        service.tokenizer = MagicMock()

        with pytest.raises(ModelNotLoadedError, match="Model or tokenizer failed to load"):
            service.generate_response("Hello")

    def test_raises_model_not_loaded_when_tokenizer_is_none(self):
        config = LLMIntegrationConfig()
        service = LLMService(config)
        service.is_loaded = True
        service.model = MagicMock()
        service.tokenizer = None

        with pytest.raises(ModelNotLoadedError, match="Model or tokenizer failed to load"):
            service.generate_response("Hello")

    def test_raises_generation_error_when_generate_returns_none(self, mock_service):
        mock_service.model.generate.return_value = None

        with pytest.raises(GenerationError, match="no output generated"):
            mock_service.generate_response("Hello")

    def test_auto_loads_model_when_not_loaded(self):
        config = LLMIntegrationConfig()
        service = LLMService(config)
        service.is_loaded = False

        with patch.object(service, "load_model") as mock_load:
            service.model = MagicMock()
            service.tokenizer = MagicMock()
            service.tokenizer.apply_chat_template.return_value = "<formatted>"

            mock_inputs = MagicMock()
            mock_inputs.input_ids = torch.tensor([[1, 2, 3]])
            mock_inputs.to.return_value = mock_inputs
            service.tokenizer.return_value = mock_inputs

            service.model.generate.return_value = torch.tensor([[1, 2, 3, 4, 5]])
            service.tokenizer.batch_decode.return_value = ["response"]

            def side_effect():
                service.is_loaded = True

            mock_load.side_effect = side_effect
            service.generate_response("Hello")
            mock_load.assert_called_once()


class TestAdapterRouting:
    def test_no_adapter_uses_base_model(self, mock_service):
        mock_service.generate_response("Hello")
        mock_service.model.generate.assert_called_once()

    @patch("swarm.integrations.llm.service.AdapterManager")
    def test_new_adapter_creates_adapter_manager(self, MockAdapterManager, mock_service):
        mock_am_instance = MagicMock()
        mock_am_instance.active_model = mock_service.model
        MockAdapterManager.return_value = mock_am_instance

        mock_service.adapter_manager = None
        mock_service.generate_response("Hello", adapter_name="v3")

        MockAdapterManager.assert_called_once_with(
            adapter_output_save_path=mock_service.adapter_output_save_path,
            base_model=mock_service.model,
        )
        mock_am_instance.load_adapter.assert_called_once_with("v3")

    def test_unavailable_adapter_falls_back_to_base_model(self, mock_service):
        mock_am = MagicMock()
        mock_am.list_available_adapters.return_value = ["v1", "v2"]
        mock_service.adapter_manager = mock_am

        mock_service.generate_response("Hello", adapter_name="nonexistent")
        mock_service.model.generate.assert_called_once()

    def test_active_adapter_uses_active_model(self, mock_service):
        mock_active_model = MagicMock()
        mock_active_model.generate.return_value = torch.tensor([[1, 2, 3, 4, 5, 6]])

        mock_am = MagicMock()
        mock_am.list_available_adapters.return_value = ["v3"]
        mock_am.list_active_adapters.return_value = ["v3"]
        mock_am.active_model = mock_active_model
        mock_service.adapter_manager = mock_am

        mock_service.generate_response("Hello", adapter_name="v3")
        mock_active_model.generate.assert_called_once()
        mock_am.hot_swap_adapter.assert_not_called()

    def test_available_but_inactive_adapter_triggers_hot_swap(self, mock_service):
        mock_active_model = MagicMock()
        mock_active_model.generate.return_value = torch.tensor([[1, 2, 3, 4, 5, 6]])

        mock_am = MagicMock()
        mock_am.list_available_adapters.return_value = ["v3"]
        mock_am.list_active_adapters.return_value = ["v1"]
        mock_am.active_model = mock_active_model
        mock_service.adapter_manager = mock_am

        mock_service.generate_response("Hello", adapter_name="v3")
        mock_am.hot_swap_adapter.assert_called_once_with("v3")


# ============================================================
# Supporting Tests (no GPU)
# ============================================================


class TestLLMIntegrationConfig:
    def test_default_model_name(self):
        config = LLMIntegrationConfig()
        assert config.model_name == "Qwen/Qwen2.5-3B-Instruct"

    def test_default_quantization_type(self):
        config = LLMIntegrationConfig()
        assert config.quantization_type == QuantizationType.INT4

    def test_default_generation_params(self):
        config = LLMIntegrationConfig()
        assert config.max_new_tokens == 1024
        assert config.max_length == 2048
        assert config.temperature == 0.7
        assert config.top_k == 50
        assert config.top_p == 0.95
        assert config.do_sample is True

    def test_default_device(self):
        config = LLMIntegrationConfig()
        assert config.device == "cuda:0"

    def test_override_via_constructor(self):
        config = LLMIntegrationConfig(
            model_name="custom/model",
            temperature=0.5,
            max_new_tokens=512,
        )
        assert config.model_name == "custom/model"
        assert config.temperature == 0.5
        assert config.max_new_tokens == 512


class TestFactoryQuantizationConfig:
    def test_int4_returns_4bit_config(self):
        result = factory_quantization_config(QuantizationType.INT4)
        assert result is bnb_4bit_config

    def test_int8_returns_8bit_config(self):
        result = factory_quantization_config(QuantizationType.INT8)
        assert result is bnb_8bit_config


# ============================================================
# Tool Calling Tests (mocked, no GPU)
# ============================================================


class TestParseToolCalls:
    def test_single_tool_call(self):
        raw = '<tool_call>\n{"name": "get_weather", "arguments": {"city": "Paris"}}\n</tool_call>'
        content, tool_calls = LLMService._parse_tool_calls(raw)
        assert content == ""
        assert len(tool_calls) == 1
        assert tool_calls[0]["name"] == "get_weather"
        assert tool_calls[0]["args"] == {"city": "Paris"}
        assert isinstance(tool_calls[0]["id"], str)

    def test_multiple_tool_calls(self):
        raw = (
            '<tool_call>\n{"name": "get_weather", "arguments": {"city": "Paris"}}\n</tool_call>'
            '<tool_call>\n{"name": "get_time", "arguments": {"timezone": "UTC"}}\n</tool_call>'
        )
        content, tool_calls = LLMService._parse_tool_calls(raw)
        assert content == ""
        assert len(tool_calls) == 2
        assert tool_calls[0]["name"] == "get_weather"
        assert tool_calls[1]["name"] == "get_time"

    def test_no_tool_calls_returns_original_content(self):
        raw = "The weather in Paris is sunny today."
        content, tool_calls = LLMService._parse_tool_calls(raw)
        assert content == raw
        assert tool_calls == []

    def test_mixed_content_and_tool_calls(self):
        raw = (
            "Let me check that for you.\n"
            '<tool_call>\n{"name": "get_weather", "arguments": {"city": "Paris"}}\n</tool_call>\n'
            "I will get back to you."
        )
        content, tool_calls = LLMService._parse_tool_calls(raw)
        assert "Let me check that for you." in content
        assert "I will get back to you." in content
        assert "<tool_call>" not in content
        assert len(tool_calls) == 1

    def test_malformed_json_is_skipped(self):
        raw = "<tool_call>\n{not valid json}\n</tool_call>"
        content, tool_calls = LLMService._parse_tool_calls(raw)
        assert tool_calls == []
        assert content == ""

    def test_missing_name_key_is_skipped(self):
        raw = '<tool_call>\n{"function": "get_weather", "arguments": {}}\n</tool_call>'
        content, tool_calls = LLMService._parse_tool_calls(raw)
        assert tool_calls == []

    def test_missing_arguments_defaults_to_empty_dict(self):
        raw = '<tool_call>\n{"name": "list_items"}\n</tool_call>'
        content, tool_calls = LLMService._parse_tool_calls(raw)
        assert len(tool_calls) == 1
        assert tool_calls[0]["args"] == {}

    def test_each_tool_call_gets_unique_id(self):
        raw = (
            '<tool_call>\n{"name": "a", "arguments": {}}\n</tool_call>'
            '<tool_call>\n{"name": "b", "arguments": {}}\n</tool_call>'
        )
        _, tool_calls = LLMService._parse_tool_calls(raw)
        assert tool_calls[0]["id"] != tool_calls[1]["id"]


class TestToolsForwarding:
    def test_tools_passed_to_apply_chat_template(self, mock_service):
        tools = [{"type": "function", "function": {"name": "get_weather"}}]
        mock_service.generate_response("Hello", tools=tools)
        call_kwargs = mock_service.tokenizer.apply_chat_template.call_args[1]
        assert call_kwargs["tools"] == tools

    def test_no_tools_omits_tools_kwarg(self, mock_service):
        mock_service.generate_response("Hello")
        call_kwargs = mock_service.tokenizer.apply_chat_template.call_args[1]
        assert "tools" not in call_kwargs

    def test_response_with_tool_calls_sets_finish_reason(self, mock_service):
        mock_service.tokenizer.batch_decode.return_value = [
            '<tool_call>\n{"name": "get_weather", "arguments": {"city": "Paris"}}\n</tool_call>'
        ]
        response = mock_service.generate_response("What is the weather?")
        assert response.finish_reason == "tool_calls"
        assert len(response.tool_calls) == 1

    def test_response_without_tool_calls_keeps_stop(self, mock_service):
        response = mock_service.generate_response("Hello")
        assert response.finish_reason == "stop"
        assert response.tool_calls == []

    def test_none_returns_none(self):
        result = factory_quantization_config(QuantizationType.NONE)
        assert result is None

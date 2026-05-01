"""Tests for GroqLLMService — focuses on the real health probe."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from swarm.integrations.llm.groq_service import GroqLLMService


def _make_config(api_key: str | None = "sk-test"):
    cfg = MagicMock()
    cfg.groq_api_key = api_key
    cfg.groq_agent_model = "llama-3.3-70b-versatile"
    cfg.groq_supervisor_model = "llama-3.1-8b-instant"
    return cfg


class TestGroqLLMServiceInit:
    def test_is_loaded_and_model_info(self):
        svc = GroqLLMService(config=_make_config())
        assert svc.is_loaded is True
        assert svc.model_info["backend"] == "groq"
        assert svc.model_info["agent_model"] == "llama-3.3-70b-versatile"
        assert svc.model_info["supervisor_model"] == "llama-3.1-8b-instant"

    def test_generate_methods_raise_not_implemented(self):
        svc = GroqLLMService(config=_make_config())
        with pytest.raises(NotImplementedError):
            svc.generate_response("hi")


@pytest.mark.asyncio
class TestGroqLLMServicePing:
    async def test_returns_false_when_api_key_missing(self):
        svc = GroqLLMService(config=_make_config(api_key=None))
        assert await svc.ping() is False

    async def test_returns_true_on_successful_models_list(self):
        svc = GroqLLMService(config=_make_config())

        client = MagicMock()
        client.models.list = AsyncMock(return_value=MagicMock())
        client.close = AsyncMock()

        with patch("groq.AsyncGroq", return_value=client):
            assert await svc.ping() is True

        client.models.list.assert_awaited_once()

    async def test_returns_false_on_timeout(self):
        svc = GroqLLMService(config=_make_config())

        async def _slow_list():
            await asyncio.sleep(10)

        client = MagicMock()
        client.models.list = _slow_list
        client.close = AsyncMock()

        # Patch the timeout to keep the test fast.
        with (
            patch("swarm.integrations.llm.groq_service._PING_TIMEOUT_SECONDS", 0.05),
            patch("groq.AsyncGroq", return_value=client),
        ):
            assert await svc.ping() is False

    async def test_returns_false_on_exception(self):
        svc = GroqLLMService(config=_make_config())

        client = MagicMock()
        client.models.list = AsyncMock(side_effect=RuntimeError("boom"))
        client.close = AsyncMock()

        with patch("groq.AsyncGroq", return_value=client):
            assert await svc.ping() is False

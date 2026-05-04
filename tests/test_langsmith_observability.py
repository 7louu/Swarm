import logging

from swarm.integrations.llm.config import LangSmithConfig
from swarm.integrations.llm.langsmith_observability import init_langsmith


class TestInitLangsmith:
    def test_disabled_when_tracing_flag_off(self, caplog):
        config = LangSmithConfig(tracing_enabled=False, api_key="any-key", project="swarm")

        with caplog.at_level(logging.INFO):
            enabled = init_langsmith(config)

        assert enabled is False

    def test_disabled_when_no_api_key(self, caplog):
        config = LangSmithConfig(tracing_enabled=True, api_key=None, project="swarm")

        with caplog.at_level(logging.WARNING):
            enabled = init_langsmith(config)

        assert enabled is False
        assert any("LANGSMITH_API_KEY" in rec.message for rec in caplog.records)

    def test_enabled_returns_true(self):
        config = LangSmithConfig(
            tracing_enabled=True,
            api_key="ls-test-key",
            project="swarm-test",
            endpoint="https://api.smith.langchain.com",
        )
        assert init_langsmith(config) is True

    def test_enabled_without_endpoint_returns_true(self):
        config = LangSmithConfig(tracing_enabled=True, api_key="ls-test-key", project="swarm", endpoint=None)
        assert init_langsmith(config) is True

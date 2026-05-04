import logging
import os

from swarm.integrations.llm.config import LangSmithConfig


def init_langsmith(config: LangSmithConfig) -> bool:
    if not config.tracing_enabled:
        logging.warning("LangSmith tracing disabled (LANGSMITH_TRACING_V2 not set)")
        return False

    if not config.api_key:
        logging.warning("LangSmith tracing requested but LANGSMITH_API_KEY is unset; tracing disabled")
        return False

    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = config.api_key
    os.environ["LANGCHAIN_PROJECT"] = config.project
    if config.endpoint:
        os.environ["LANGCHAIN_ENDPOINT"] = config.endpoint

    logging.warning("LangSmith tracing enabled (project=%s)", config.project)
    return True

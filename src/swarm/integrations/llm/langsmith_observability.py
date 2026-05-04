import logging

from swarm.integrations.llm.config import LangSmithConfig


def init_langsmith(config: LangSmithConfig) -> bool:
    if not config.tracing_enabled:
        logging.info("LangSmith tracing disabled (LANGCHAIN_TRACING_V2 not set)")
        return False

    if not config.api_key:
        logging.warning("LangSmith tracing requested but LANGCHAIN_API_KEY is unset; tracing disabled")
        return False

    logging.info("LangSmith tracing enabled (project=%s)", config.project)
    return True

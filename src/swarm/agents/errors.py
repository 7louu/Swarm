from __future__ import annotations


class AgentExecutionError(Exception):
    code: str = "agent_failed"
    http_status: int = 500
    retriable: bool = True

    def __init__(self, message: str = "Agent execution failed", *, code: str | None = None) -> None:
        super().__init__(message)
        if code is not None:
            self.code = code


class AgentLLMError(AgentExecutionError):
    code = "llm_unavailable"
    http_status = 502
    retriable = True


class AgentTimeoutError(AgentExecutionError):
    code = "timeout"
    http_status = 504
    retriable = True

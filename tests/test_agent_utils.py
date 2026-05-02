from swarm.agents.agent_utils import (
    DEFAULT_LLM_TIMEOUT_SECONDS,
    DEFAULT_TOOL_TIMEOUT_SECONDS,
    HANDOFF_INSTRUCTIONS,
    MAX_TOOL_ITERATIONS,
    SANITIZED_ERROR_MESSAGE,
)

# Constants


class TestConstants:
    def test_max_tool_iterations(self):
        assert MAX_TOOL_ITERATIONS == 5

    def test_sanitized_error_no_internals(self):
        assert "traceback" not in SANITIZED_ERROR_MESSAGE.lower()
        assert "exception" not in SANITIZED_ERROR_MESSAGE.lower()

    def test_default_timeouts(self):
        assert DEFAULT_LLM_TIMEOUT_SECONDS == 60.0
        assert DEFAULT_TOOL_TIMEOUT_SECONDS == 30.0

    def test_handoff_instructions_mentions_handoff_tools(self):
        assert "finish_turn" in HANDOFF_INSTRUCTIONS
        assert "request_handoff" in HANDOFF_INSTRUCTIONS
        assert "tech_support" in HANDOFF_INSTRUCTIONS

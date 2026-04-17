from swarm.agents.agent_utils import (
    MAX_TOOL_ITERATIONS,
    SANITIZED_ERROR_MESSAGE,
    detect_transfer,
    strip_transfer_signal,
)

# ── detect_transfer ──────────────────────────────────────────────


class TestDetectTransfer:
    def test_explicit_signal(self):
        assert detect_transfer("[TRANSFER] routing to sales") is True

    def test_explicit_signal_mid_text(self):
        assert detect_transfer("Some text [TRANSFER] more text") is True

    def test_fallback_phrase_transfer_you_to(self):
        assert detect_transfer("Let me transfer you to the sales team") is True

    def test_fallback_phrase_not_my_area(self):
        assert detect_transfer("That's not my area of expertise") is True

    def test_fallback_phrase_outside_my_expertise(self):
        assert detect_transfer("This is outside my expertise") is True

    def test_fallback_phrase_case_insensitive(self):
        assert detect_transfer("THE SUPPORT TEAM can help you") is True

    def test_no_signal_normal_response(self):
        assert detect_transfer("Here is how to fix the bug...") is False

    def test_no_signal_empty_string(self):
        assert detect_transfer("") is False


# ── strip_transfer_signal ────────────────────────────────────────


class TestStripTransferSignal:
    def test_removes_signal(self):
        result = strip_transfer_signal("[TRANSFER] routing to sales team")
        assert result == "routing to sales team"

    def test_signal_mid_text(self):
        result = strip_transfer_signal("Some text [TRANSFER] more text")
        assert result == "Some text  more text"

    def test_no_signal_unchanged(self):
        result = strip_transfer_signal("no transfer here")
        assert result == "no transfer here"


# ── Constants ────────────────────────────────────────────────────


class TestConstants:
    def test_max_tool_iterations(self):
        assert MAX_TOOL_ITERATIONS == 5

    def test_sanitized_error_no_internals(self):
        assert "traceback" not in SANITIZED_ERROR_MESSAGE.lower()
        assert "exception" not in SANITIZED_ERROR_MESSAGE.lower()

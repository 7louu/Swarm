"""Tests for the keyword-based router classifier."""

import pytest

from swarm.agents.router_classifier import classify


class TestKeywordClassifier:
    @pytest.mark.parametrize(
        "message, expected",
        [
            ("My deployment is broken and the server crashed", "tech_support"),
            ("I'm getting a 404 error on the endpoint", "tech_support"),
            ("Need help debugging this exception", "tech_support"),
            ("What is your pricing plan?", "sales"),
            ("Can I schedule a demo?", "sales"),
            ("I want to upgrade my subscription", "sales"),
            ("What's the status of the sprint?", "project_management"),
            ("Assign these tasks to the backlog", "project_management"),
            ("Draft a LinkedIn post about our launch", "marketing"),
            ("Help me with content for the campaign", "marketing"),
        ],
    )
    def test_obvious_classifications(self, message, expected):
        result = classify(message)
        assert result.classification == expected
        assert result.confidence >= 0.75

    def test_empty_message_returns_unknown(self):
        result = classify("")
        assert result.classification == "unknown"
        assert result.confidence == 0.0

    def test_whitespace_only_returns_unknown(self):
        result = classify("   \n  ")
        assert result.classification == "unknown"

    def test_no_keyword_match_returns_unknown(self):
        result = classify("Hello there how are you today")
        assert result.classification == "unknown"
        assert result.confidence == 0.0

    def test_strong_match_high_confidence(self):
        result = classify("My server crashed and I'm getting a 404 error in the logs")
        assert result.classification == "tech_support"
        assert result.confidence == 0.95

    def test_single_match_lower_confidence(self):
        result = classify("Tell me about your demo")
        assert result.classification == "sales"
        assert result.confidence == 0.75

    def test_tie_returns_unknown(self):
        # One tech_support hit ("error") and one marketing hit ("post")
        result = classify("error post")
        assert result.classification == "unknown"

    def test_case_insensitive(self):
        result = classify("MY DEPLOYMENT IS BROKEN")
        assert result.classification == "tech_support"

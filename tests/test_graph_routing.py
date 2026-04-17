import pytest
from langchain_core.messages import HumanMessage
from langgraph.graph import END

from swarm.agents.graph import (
    MAX_TRANSFERS,
    route_from_classification,
    should_transfer,
    unknown_handler_node,
)
from swarm.agents.state import AgentState


def _make_state(**overrides) -> AgentState:
    defaults: AgentState = {
        "messages": [HumanMessage(content="Hello")],
        "current_agent": "router",
        "classification": "unknown",
        "session_id": "test-session",
        "transfer_requested": False,
        "classification_confidence": 0.0,
        "transfer_count": 0,
    }
    defaults.update(overrides)
    return defaults


# ── route_from_classification ────────────────────────────────────


class TestRouteFromClassification:
    def test_routes_tech_support(self):
        state = _make_state(classification="tech_support")
        assert route_from_classification(state) == "tech_support"

    def test_routes_sales(self):
        state = _make_state(classification="sales")
        assert route_from_classification(state) == "sales"

    def test_routes_project_management(self):
        state = _make_state(classification="project_management")
        assert route_from_classification(state) == "project_manager"

    def test_routes_marketing(self):
        state = _make_state(classification="marketing")
        assert route_from_classification(state) == "marketing"

    def test_routes_unknown(self):
        state = _make_state(classification="unknown")
        assert route_from_classification(state) == "unknown_handler"

    def test_routes_unexpected_value_to_unknown(self):
        state = _make_state(classification="billing")
        assert route_from_classification(state) == "unknown_handler"

    def test_routes_empty_string_to_unknown(self):
        state = _make_state(classification="")
        assert route_from_classification(state) == "unknown_handler"


# ── should_transfer ──────────────────────────────────────────────


class TestShouldTransfer:
    def test_no_transfer_returns_end(self):
        state = _make_state(transfer_requested=False)
        assert should_transfer(state) == END

    def test_transfer_under_limit_returns_router(self):
        state = _make_state(transfer_requested=True, transfer_count=0)
        assert should_transfer(state) == "router"

    def test_transfer_at_limit_returns_end(self):
        state = _make_state(transfer_requested=True, transfer_count=MAX_TRANSFERS)
        assert should_transfer(state) == END

    def test_transfer_over_limit_returns_end(self):
        state = _make_state(transfer_requested=True, transfer_count=MAX_TRANSFERS + 1)
        assert should_transfer(state) == END

    def test_transfer_one_below_limit_returns_router(self):
        state = _make_state(transfer_requested=True, transfer_count=MAX_TRANSFERS - 1)
        assert should_transfer(state) == "router"


# ── unknown_handler_node ─────────────────────────────────────────


class TestUnknownHandlerNode:
    @pytest.mark.asyncio
    async def test_returns_fallback_message(self):
        state = _make_state()
        result = await unknown_handler_node(state, config={"configurable": {}})

        assert result["current_agent"] == "unknown_handler"
        assert len(result["messages"]) == 1
        assert "not sure how to help" in result["messages"][0].content

    @pytest.mark.asyncio
    async def test_does_not_request_transfer(self):
        state = _make_state()
        result = await unknown_handler_node(state, config={"configurable": {}})

        assert "transfer_requested" not in result

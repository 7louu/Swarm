"""Tests for build_supervisor_graph and route_from_supervisor."""

from __future__ import annotations

import pytest
from langgraph.graph import END

from swarm.agents.graph import build_supervisor_graph, route_from_supervisor
from swarm.agents.registry import FINISH
from swarm.agents.state import AgentState


def _make_state(**overrides) -> AgentState:
    defaults: AgentState = {
        "messages": [],
        "current_agent": "supervisor",
        "session_id": "test-session",
        "next_agent": None,
        "agent_trail": [],
        "hop_count": 0,
    }
    defaults.update(overrides)
    return defaults


class TestRouteFromSupervisor:
    @pytest.mark.parametrize(
        "agent_name",
        ["tech_support", "sales", "project_manager", "marketing"],
    )
    def test_routes_to_specialist(self, agent_name):
        state = _make_state(next_agent=agent_name)
        assert route_from_supervisor(state) == agent_name

    def test_finish_routes_to_end(self):
        state = _make_state(next_agent=FINISH)
        assert route_from_supervisor(state) == END

    def test_unknown_routes_to_end(self):
        state = _make_state(next_agent="unknown")
        assert route_from_supervisor(state) == END

    def test_none_routes_to_end(self):
        state = _make_state(next_agent=None)
        assert route_from_supervisor(state) == END

    def test_unexpected_value_routes_to_end(self):
        state = _make_state(next_agent="billing")
        assert route_from_supervisor(state) == END


class TestBuildSupervisorGraph:
    def test_compiles(self):
        graph = build_supervisor_graph()
        assert graph is not None

    def test_supervisor_is_entry_node(self):
        graph = build_supervisor_graph()
        # Compiled graph exposes its node set; just confirm supervisor + the
        # 4 specialists are present.
        node_names = set(graph.get_graph().nodes.keys())
        assert "supervisor" in node_names
        for specialist in ("tech_support", "sales", "project_manager", "marketing"):
            assert specialist in node_names

    def test_compiles_without_checkpointer_by_default(self):
        graph = build_supervisor_graph()
        assert graph.checkpointer is None

    def test_forwards_checkpointer_to_compile(self):
        from unittest.mock import MagicMock

        from langgraph.checkpoint.base import BaseCheckpointSaver

        checkpointer = MagicMock(spec=BaseCheckpointSaver)
        graph = build_supervisor_graph(checkpointer=checkpointer)
        assert graph.checkpointer is checkpointer

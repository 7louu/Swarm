"""Unit tests for AgentState.

Verifies the new supervisor-architecture fields are present and the
agent_trail reducer behaves as append-only across concurrent updates.
"""

from __future__ import annotations

from swarm.agents.state import AgentState, TrailEntry, _append_trail


class TestAgentStateShape:
    def test_legacy_fields_still_declared(self):
        # Type-checker level: present in __annotations__, runtime tolerant.
        annotations = AgentState.__annotations__
        for legacy in (
            "classification",
            "transfer_requested",
            "classification_confidence",
            "transfer_count",
        ):
            assert legacy in annotations

    def test_new_supervisor_fields_declared(self):
        annotations = AgentState.__annotations__
        for new_field in ("next_agent", "handoff_context", "agent_trail", "hop_count"):
            assert new_field in annotations

    def test_state_can_be_constructed_with_only_stable_fields(self):
        # total=False allows partial construction. Older code paths set the
        # legacy block; new code paths set the supervisor block. Both must
        # type-check and round-trip as plain dicts.
        state: AgentState = {
            "messages": [],
            "current_agent": "router",
            "session_id": "abc",
        }
        assert state["current_agent"] == "router"

    def test_state_accepts_new_fields(self):
        state: AgentState = {
            "messages": [],
            "current_agent": "supervisor",
            "session_id": "abc",
            "next_agent": "sales",
            "handoff_context": {"reason": "initial_route", "from_agent": None},
            "agent_trail": [],
            "hop_count": 0,
        }
        assert state["next_agent"] == "sales"


class TestAppendTrailReducer:
    def _entry(self, hop: int, to_agent: str) -> TrailEntry:
        return {
            "hop": hop,
            "from_agent": None,
            "to_agent": to_agent,
            "reason": "test",
            "ts": "2026-05-01T00:00:00Z",
        }

    def test_appends_right_to_left(self):
        left = [self._entry(1, "sales")]
        right = [self._entry(2, "project_manager")]
        out = _append_trail(left, right)
        assert [e["to_agent"] for e in out] == ["sales", "project_manager"]

    def test_handles_none_left(self):
        right = [self._entry(1, "sales")]
        out = _append_trail(None, right)
        assert out == right

    def test_handles_none_right(self):
        left = [self._entry(1, "sales")]
        out = _append_trail(left, None)
        assert out == left

    def test_handles_both_none(self):
        assert _append_trail(None, None) == []

    def test_does_not_mutate_inputs(self):
        left = [self._entry(1, "sales")]
        right = [self._entry(2, "marketing")]
        _ = _append_trail(left, right)
        assert len(left) == 1
        assert len(right) == 1

    def test_empty_lists_are_idempotent(self):
        assert _append_trail([], []) == []

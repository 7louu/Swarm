"""Unit tests for the static agent registry.

The registry is side-effect-free: tests are pure data assertions plus the
small `resolve_agent_name` / `get_display_name` helpers.
"""

from __future__ import annotations

from swarm.agents.registry import (
    AGENT_REGISTRY,
    FINISH,
    AgentSpec,
    get_display_name,
    resolve_agent_name,
)
from swarm.api.services.feature_flags import AGENT_FLAG_KEYS, CLASSIFICATION_TO_FLAG


class TestAgentRegistryShape:
    def test_four_specialists_registered(self):
        assert set(AGENT_REGISTRY.keys()) == {
            "tech_support",
            "sales",
            "project_manager",
            "marketing",
        }

    def test_each_entry_is_agentspec(self):
        for spec in AGENT_REGISTRY.values():
            assert isinstance(spec, AgentSpec)

    def test_registry_key_matches_spec_name(self):
        for key, spec in AGENT_REGISTRY.items():
            assert key == spec.name

    def test_finish_sentinel_value(self):
        assert FINISH == "FINISH"
        assert FINISH not in AGENT_REGISTRY


class TestRegistryConsistencyWithFeatureFlags:
    def test_every_feature_flag_is_known(self):
        for spec in AGENT_REGISTRY.values():
            assert spec.feature_flag in AGENT_FLAG_KEYS

    def test_every_known_flag_has_an_agent(self):
        registered_flags = {spec.feature_flag for spec in AGENT_REGISTRY.values()}
        assert registered_flags == set(AGENT_FLAG_KEYS)

    def test_classification_aliases_match_legacy_mapping(self):
        # CLASSIFICATION_TO_FLAG is keyed by the legacy classification labels
        # (e.g. "project_management"). resolve_agent_name should map every
        # legacy classification back to a real registry entry.
        for classification in CLASSIFICATION_TO_FLAG:
            resolved = resolve_agent_name(classification)
            assert resolved is not None
            assert resolved in AGENT_REGISTRY


class TestResolveAgentName:
    def test_canonical_name_resolves_to_itself(self):
        for name in AGENT_REGISTRY:
            assert resolve_agent_name(name) == name

    def test_legacy_alias_resolves(self):
        assert resolve_agent_name("project_management") == "project_manager"

    def test_unknown_label_returns_none(self):
        assert resolve_agent_name("unknown") is None
        assert resolve_agent_name("FINISH") is None
        assert resolve_agent_name("not_an_agent") is None


class TestDisplayName:
    def test_known_agent_uses_display_name(self):
        assert get_display_name("project_manager") == "Project Manager"
        assert get_display_name("tech_support") == "Tech Support"

    def test_unknown_falls_back_to_input(self):
        assert get_display_name("not_an_agent") == "not_an_agent"

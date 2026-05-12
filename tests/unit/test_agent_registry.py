import pytest

from swarm.agents.registry import AGENT_REGISTRY, FINISH, get_display_name, resolve_agent_name


@pytest.mark.unit
def test_resolve_canonical_agent_name():
    assert resolve_agent_name("tech_support") == "tech_support"
    assert resolve_agent_name("marketing") == "marketing"


@pytest.mark.unit
def test_resolve_alias_returns_canonical():
    assert resolve_agent_name("project_management") == "project_manager"


@pytest.mark.unit
def test_unknown_label_returns_none_and_finish_is_uppercase():
    assert resolve_agent_name("nonsense") is None
    assert FINISH == "FINISH"
    assert get_display_name("tech_support") == AGENT_REGISTRY["tech_support"].display_name
    assert get_display_name("unknown_thing") == "unknown_thing"

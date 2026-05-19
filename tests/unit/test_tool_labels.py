import pytest

from swarm.agents.tool_labels import TOOL_LABELS, get_tool_label


@pytest.mark.unit
def test_all_known_tools_have_labels():
    expected = {
        "knowledge_search",
        "create_ticket",
        "update_ticket",
        "list_tickets",
        "escalate_ticket",
        "list_projects",
        "create_project",
        "create_task",
        "update_task",
        "list_tasks",
        "create_lead",
        "update_lead",
        "qualify_lead",
        "create_draft",
        "update_draft",
        "list_drafts",
        "approve_draft",
        "publish_draft",
        "list_schedules",
        "create_schedule",
        "list_calendar_events",
        "create_calendar_event",
        "finish_turn",
        "request_handoff",
    }
    assert set(TOOL_LABELS.keys()) == expected


@pytest.mark.unit
def test_get_tool_label_returns_mapped_string():
    assert get_tool_label("knowledge_search") == "Searching knowledge base"
    assert get_tool_label("finish_turn") == "Completing task"
    assert get_tool_label("request_handoff") == "Coordinating with team"
    assert get_tool_label("publish_draft") == "Publishing to LinkedIn"


@pytest.mark.unit
def test_get_tool_label_fallback_for_unknown_tool():
    result = get_tool_label("some_unknown_tool")
    assert result == "Some Unknown Tool"


@pytest.mark.unit
def test_all_labels_are_non_empty_strings():
    for tool_name, label in TOOL_LABELS.items():
        assert isinstance(label, str), f"{tool_name} label is not a string"
        assert label.strip(), f"{tool_name} label is empty"

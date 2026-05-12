import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph.message import add_messages

from swarm.agents.state import _append_trail


@pytest.mark.unit
def test_add_messages_appends_to_existing_list():
    left = [HumanMessage(content="hi")]
    right = [AIMessage(content="hello")]
    merged = add_messages(left, right)
    assert len(merged) == 2
    assert merged[0].content == "hi"
    assert merged[1].content == "hello"


@pytest.mark.unit
def test_append_trail_concatenates_entries():
    a = [{"hop": 1, "from_agent": None, "to_agent": "sales", "reason": "r", "ts": "t"}]
    b = [{"hop": 2, "from_agent": "sales", "to_agent": "FINISH", "reason": "done", "ts": "t"}]
    out = _append_trail(a, b)
    assert [e["hop"] for e in out] == [1, 2]


@pytest.mark.unit
def test_append_trail_handles_none_inputs():
    assert _append_trail(None, None) == []
    entry = [{"hop": 1, "from_agent": None, "to_agent": "x", "reason": "r", "ts": "t"}]
    assert _append_trail(None, entry) == entry
    assert _append_trail(entry, None) == entry

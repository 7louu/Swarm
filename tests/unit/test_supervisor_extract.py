import pytest

from swarm.agents.supervisor import _extract_next_agent


@pytest.mark.unit
def test_extracts_label_from_plain_json():
    assert _extract_next_agent('{"next_agent": "tech_support"}') == "tech_support"


@pytest.mark.unit
def test_extracts_label_from_fenced_code_block():
    raw = '```json\n{"next_agent": "sales"}\n```'
    assert _extract_next_agent(raw) == "sales"


@pytest.mark.unit
def test_rejects_invalid_label():
    assert _extract_next_agent('{"next_agent": "bogus"}') is None


@pytest.mark.unit
def test_rejects_malformed_json():
    assert _extract_next_agent("not json at all") is None
    assert _extract_next_agent('{"next_agent": ') is None


@pytest.mark.unit
def test_rejects_empty_or_missing_field():
    assert _extract_next_agent("") is None
    assert _extract_next_agent('{"reasoning": "x"}') is None
    assert _extract_next_agent('{"next_agent": 42}') is None

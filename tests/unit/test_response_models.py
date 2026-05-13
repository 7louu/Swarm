from datetime import datetime, timezone

import pytest

from swarm.tools.response import ToolResponse
from swarm.utils.response import ModelResponse


@pytest.mark.unit
def test_model_response_serializes_to_dict_with_all_fields():
    response = ModelResponse(
        content="hi",
        model_name="fake",
        generation_time_seconds=0.1,
        input_tokens=2,
        output_tokens=1,
        finish_reason="stop",
        created_at=datetime(2026, 5, 12, tzinfo=timezone.utc),
    )
    payload = response.model_dump()
    assert payload["content"] == "hi"
    assert payload["tool_calls"] == []


@pytest.mark.unit
def test_tool_response_defaults():
    response = ToolResponse(success=True, data={"x": 1}, metadata={"tool": "t"})
    assert response.error is None
    assert response.has_more is False

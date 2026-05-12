from typing import Type

import pytest
from pydantic import BaseModel, Field

from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse


class _Args(BaseModel):
    text: str = Field(min_length=1)


class _DummyTool(SwarmBaseTool):
    name: str = "dummy"
    description: str = "test tool"
    args_schema: Type[BaseModel] = _Args

    async def _arun(self, text: str) -> ToolResponse:
        if text == "boom":
            return self._build_error_response("boom")
        return self._build_success_response(data={"echo": text}, metadata={"k": "v"})


@pytest.mark.unit
async def test_success_response_carries_data_and_tool_metadata():
    tool = _DummyTool()
    response = await tool._arun(text="hi")
    assert response.success is True
    assert response.data == {"echo": "hi"}
    assert response.metadata["tool"] == "dummy"
    assert response.metadata["k"] == "v"


@pytest.mark.unit
async def test_error_response_marks_failure_and_records_error_text():
    tool = _DummyTool()
    response = await tool._arun(text="boom")
    assert response.success is False
    assert response.error == "boom"


@pytest.mark.unit
def test_require_user_id_returns_error_when_missing():
    tool = _DummyTool()
    response = tool._require_user_id()
    assert response is not None
    assert response.success is False

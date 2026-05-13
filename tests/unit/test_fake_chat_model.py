import json

import pytest
from langchain_core.messages import HumanMessage

from swarm.integrations.llm.fake_chat_model import FakeChatModel, FakeLLMService


@pytest.mark.unit
async def test_supervisor_returns_valid_json_with_next_agent():
    model = FakeChatModel(role="supervisor")
    result = await model._agenerate([HumanMessage(content="I need help with a billing issue")])
    payload = json.loads(result.generations[0].message.content)
    assert payload["next_agent"] == "tech_support"


@pytest.mark.unit
@pytest.mark.parametrize(
    "text, expected",
    [
        ("close this deal", "sales"),
        ("the app crashes", "tech_support"),
    ],
)
async def test_supervisor_routing_by_keyword(text, expected):
    model = FakeChatModel(role="supervisor")
    result = await model._agenerate([HumanMessage(content=text)])
    assert json.loads(result.generations[0].message.content)["next_agent"] == expected


@pytest.mark.unit
async def test_agent_role_returns_canned_specialist_reply():
    model = FakeChatModel(role="agent")
    result = await model._agenerate([HumanMessage(content="run the sales demo")])
    assert "Sales" in result.generations[0].message.content or "lead" in result.generations[0].message.content


@pytest.mark.unit
async def test_astream_yields_multiple_chunks():
    model = FakeChatModel(role="agent")
    chunks = [c async for c in model._astream([HumanMessage(content="bug report")])]
    assert len(chunks) >= 2
    assert "".join(c.message.content for c in chunks).strip()


@pytest.mark.unit
async def test_fake_llm_service_ping_and_generate():
    service = FakeLLMService()
    assert await service.ping() is True
    response = await service.generate_async("LinkedIn campaign idea")
    assert response.content
    assert response.model_name == "fake"

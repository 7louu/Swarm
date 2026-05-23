---
title: Testing
order: 2
tags: [testing, pytest, fixtures, mocks]
summary: Test structure, conftest fixtures, mocking patterns, and coverage targets.
audience: engineer
last_updated: "2026-05-23"
---

# Testing

## Structure

All tests live in `tests/`. Files follow `test_{domain}.py` naming:

| File | Tests |
|------|-------|
| `test_auth_routes.py` | Login, register, refresh, me |
| `test_auth.py` | JWT encode/decode, password hashing |
| `test_chat_routes.py` | WebSocket chat, session CRUD |
| `test_conversation_service.py` | ConversationService unit tests |
| `test_agent_tools.py` | Each tool with fake repositories |
| `test_agents_routes.py` | Agent profile API |
| `test_workspace_routes.py` | Tickets, leads, projects, tasks, drafts |
| `test_admin_analytics_routes.py` | Analytics endpoints |
| `test_admin_audit_log_routes.py` | Audit log queries |
| `test_admin_users_routes.py` | Admin user management |
| `test_feature_flags.py` | Feature flag toggle + enforcement |
| `test_integrations_routes.py` | Integration connection/disconnect |
| `tests/integration/` | End-to-end route integration tests |

## conftest.py

The root `conftest.py` provides:

| Fixture | Type | What it creates |
|---------|------|----------------|
| `app` | `FastAPI` | Real app with `TestClient` overrides |
| `client` | `TestClient` | HTTP client for the app |
| `db_session` | `AsyncSession` | In-memory SQLite session |
| `super_user` | `User` | Super-admin user row |
| `admin_user` | `User` | Admin user row |
| `regular_user` | `User` | Normal user row |
| `auth_cookies` | `dict` | `{"swarm_session": "<jwt>"}` for each user |

LangSmith is disabled for all tests via:
```python
os.environ["SWARM_LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
```

## Async test pattern

```python
import pytest

@pytest.mark.asyncio
async def test_something(client, auth_cookies):
    response = client.get(
        "/api/resource",
        cookies=auth_cookies["super_user"],
    )
    assert response.status_code == 200
```

## Mocking external services

### LLM (Groq)
```python
@pytest.fixture
def mock_llm(monkeypatch):
    mock = AsyncMock()
    mock.ainvoke.return_value = AIMessage(content="test")
    mock.bind_tools = MagicMock(return_value=mock)
    monkeypatch.setattr("swarm.agents.agent_node.build_chat_model", lambda *a, **kw: mock)
    return mock
```

### HubSpot repository
```python
class FakeTicketRepository:
    async def list_tickets(self, **_):
        return []
    async def create_ticket(self, **data):
        return {"id": "fake-1", **data}

@pytest.fixture
def patch_ticket_repo(monkeypatch):
    monkeypatch.setattr(
        "swarm.tools.ticket_tools.make_ticket_repository",
        lambda *a, **kw: FakeTicketRepository(),
    )
```

### WebSocket tests
```python
def test_ws_auth_required(client):
    with client.websocket_connect("/api/chat/ws/some-session-id") as ws:
        data = ws.receive_json()
    assert data["code"] == 1008  # Policy violation
```

Use `client.websocket_connect(url, cookies={...})` — do NOT bypass `dependency_overrides` with raw session generators.

## Running a subset

```powershell
# One file
pytest tests/test_auth_routes.py -v

# One test
pytest tests/test_auth_routes.py::TestLogin::test_valid_credentials -v

# By marker
pytest tests/ -m "not gpu" -v

# With coverage
pytest tests/ -m "not gpu" --cov=swarm --cov-report=term-missing
```

## Coverage targets

| Module | Target |
|--------|--------|
| `api/routes/` | > 90% |
| `api/services/` | > 80% |
| `agents/` | > 75% |
| `tools/` | > 85% |
| `integrations/` | > 70% |

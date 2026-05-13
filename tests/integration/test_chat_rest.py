import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_create_list_rename_delete_chat_session(user_client: AsyncClient):
    create = await user_client.post("/api/chat/session", json={"title": "Hello"})
    assert create.status_code == 201, create.text
    session_id = create.json()["session_id"]

    listing = await user_client.get("/api/chat/sessions")
    assert listing.status_code == 200
    assert any(s["session_id"] == session_id for s in listing.json()["sessions"])

    renamed = await user_client.patch(
        f"/api/chat/session/{session_id}/title",
        json={"title": "Renamed"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Renamed"

    deleted = await user_client.delete(f"/api/chat/session/{session_id}")
    assert deleted.status_code == 204


@pytest.mark.integration
async def test_history_for_fresh_session_is_empty(user_client: AsyncClient):
    create = await user_client.post("/api/chat/session", json={"title": "Empty"})
    session_id = create.json()["session_id"]

    history = await user_client.get(f"/api/chat/history/{session_id}")
    assert history.status_code == 200
    body = history.json()
    assert body["messages"] == []
    assert body["pending_interrupt"] is None


@pytest.mark.integration
async def test_unauthenticated_session_list_is_rejected(client: AsyncClient):
    response = await client.get("/api/chat/sessions")
    assert response.status_code == 401

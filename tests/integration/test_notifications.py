import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_notifications_endpoint_returns_empty_list_for_new_user(user_client: AsyncClient):
    response = await user_client.get("/api/notifications")
    assert response.status_code == 200
    body = response.json()
    assert body["items"] == []
    assert body["total"] == 0

import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_list_schedules_is_empty_for_new_user(user_client: AsyncClient):
    response = await user_client.get("/api/automation/schedules")
    assert response.status_code == 200
    assert response.json()["items"] == []


@pytest.mark.integration
async def test_schedules_require_authentication(client: AsyncClient):
    response = await client.get("/api/automation/schedules")
    assert response.status_code == 401

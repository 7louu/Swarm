import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_admin_overview_returns_kpi_shape(admin_client: AsyncClient):
    response = await admin_client.get("/api/admin/analytics/overview")
    assert response.status_code == 200
    body = response.json()
    assert "dau" in body
    assert "mau" in body
    assert "active_sessions" in body


@pytest.mark.integration
async def test_admin_messages_endpoint_responds_ok(admin_client: AsyncClient):
    response = await admin_client.get("/api/admin/analytics/messages?window=7d")
    assert response.status_code == 200
    assert isinstance(response.json(), dict)

import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_platform_admin_lists_seeded_agent_flags(platform_admin_client: AsyncClient):
    response = await platform_admin_client.get("/api/admin/feature-flags")
    assert response.status_code == 200
    keys = {f["key"] for f in response.json()["flags"]}
    assert {"agent_tech_support", "agent_sales", "agent_project_manager", "agent_marketing"} <= keys


@pytest.mark.integration
async def test_platform_admin_can_toggle_agent_flag(platform_admin_client: AsyncClient):
    response = await platform_admin_client.patch(
        "/api/admin/feature-flags/agent_sales",
        json={"enabled": False},
    )
    assert response.status_code == 200, response.text
    assert response.json()["enabled"] is False

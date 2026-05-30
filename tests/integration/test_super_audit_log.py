import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_platform_audit_log_is_paginated(platform_admin_client: AsyncClient, user):
    await platform_admin_client.patch(f"/api/admin/users/{user.id}", json={"role": "admin"})

    response = await platform_admin_client.get("/api/platform/audit-log?page=1&page_size=20")
    assert response.status_code == 200
    body = response.json()
    actions = {entry["action"] for entry in body["items"]}
    assert "user.role_change" in actions

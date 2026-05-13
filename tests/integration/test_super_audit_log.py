import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_super_audit_log_is_paginated(super_admin_client: AsyncClient, user):
    await super_admin_client.patch(f"/api/admin/users/{user.id}", json={"role": "admin"})

    response = await super_admin_client.get("/api/super/audit-log?page=1&page_size=20")
    assert response.status_code == 200
    body = response.json()
    actions = {entry["action"] for entry in body["items"]}
    assert "user.role_change" in actions

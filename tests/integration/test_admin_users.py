import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_admin_lists_users_with_pagination(admin_client: AsyncClient, user, admin):
    response = await admin_client.get("/api/admin/users?page=1&page_size=10")
    assert response.status_code == 200
    body = response.json()
    emails = {item["email"] for item in body["items"]}
    assert user.email in emails
    assert admin.email in emails


@pytest.mark.integration
async def test_platform_admin_can_promote_user_to_admin(platform_admin_client: AsyncClient, user):
    response = await platform_admin_client.patch(
        f"/api/admin/users/{user.id}",
        json={"role": "admin"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["role"] == "admin"


@pytest.mark.integration
async def test_admin_cannot_change_roles(admin_client: AsyncClient, user):
    response = await admin_client.patch(
        f"/api/admin/users/{user.id}",
        json={"role": "admin"},
    )
    assert response.status_code == 403

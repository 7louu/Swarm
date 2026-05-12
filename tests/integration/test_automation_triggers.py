import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_create_list_delete_trigger_round_trip(user_client: AsyncClient):
    create = await user_client.post(
        "/api/automation/triggers",
        json={"label": "Daily brief"},
    )
    assert create.status_code == 201, create.text
    trigger_id = create.json()["id"]
    slug = create.json()["slug"]
    assert slug

    listing = await user_client.get("/api/automation/triggers")
    assert listing.status_code == 200
    assert any(t["id"] == trigger_id for t in listing.json()["items"])

    deleted = await user_client.delete(f"/api/automation/triggers/{trigger_id}")
    assert deleted.status_code == 204


@pytest.mark.integration
async def test_trigger_update_rejects_empty_label(user_client: AsyncClient):
    create = await user_client.post("/api/automation/triggers", json={"label": "Brief"})
    trigger_id = create.json()["id"]

    response = await user_client.patch(
        f"/api/automation/triggers/{trigger_id}",
        json={"label": ""},
    )
    assert response.status_code == 422


@pytest.mark.integration
async def test_unauthenticated_trigger_list_is_rejected(client: AsyncClient):
    response = await client.get("/api/automation/triggers")
    assert response.status_code == 401

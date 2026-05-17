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


@pytest.mark.integration
async def test_run_trigger_queues_job_and_updates_last_triggered_at(user_client: AsyncClient):
    create = await user_client.post(
        "/api/automation/triggers",
        json={"label": "Run now test"},
    )
    assert create.status_code == 201, create.text
    trigger_id = create.json()["id"]
    assert create.json()["last_triggered_at"] is None

    run = await user_client.post(f"/api/automation/triggers/{trigger_id}/run")
    assert run.status_code == 200, run.text
    body = run.json()
    assert body["status"] == "queued"
    assert body["run_id"] is not None

    listing = await user_client.get("/api/automation/triggers")
    trigger = next(t for t in listing.json()["items"] if t["id"] == trigger_id)
    assert trigger["last_triggered_at"] is not None


@pytest.mark.integration
async def test_run_trigger_disabled_returns_403(user_client: AsyncClient):
    create = await user_client.post(
        "/api/automation/triggers",
        json={"label": "Disabled trigger"},
    )
    assert create.status_code == 201, create.text
    trigger_id = create.json()["id"]

    await user_client.patch(f"/api/automation/triggers/{trigger_id}", json={"enabled": False})

    run = await user_client.post(f"/api/automation/triggers/{trigger_id}/run")
    assert run.status_code == 403


@pytest.mark.integration
async def test_run_trigger_cross_user_returns_404(
    user_client: AsyncClient,
    admin_client: AsyncClient,
):
    create = await admin_client.post(
        "/api/automation/triggers",
        json={"label": "Admin trigger"},
    )
    assert create.status_code == 201, create.text
    trigger_id = create.json()["id"]

    run = await user_client.post(f"/api/automation/triggers/{trigger_id}/run")
    assert run.status_code == 404

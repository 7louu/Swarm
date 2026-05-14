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


@pytest.mark.integration
async def test_create_daily_schedule_round_trip(user_client: AsyncClient):
    payload = {
        "label": "Daily digest",
        "frequency": "daily",
        "hour": 9,
        "action": "content_generation",
        "payload": {},
    }
    resp = await user_client.post("/api/automation/schedules", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["frequency"] == "daily"
    assert data["label"] == "Daily digest"
    schedule_id = data["id"]

    list_resp = await user_client.get("/api/automation/schedules")
    assert list_resp.status_code == 200
    ids = [s["id"] for s in list_resp.json()["items"]]
    assert schedule_id in ids


@pytest.mark.integration
async def test_create_weekly_schedule_round_trip(user_client: AsyncClient):
    payload = {
        "label": "Weekly report",
        "frequency": "weekly",
        "hour": 10,
        "day_of_week": 1,
        "action": "content_generation",
        "payload": {},
    }
    resp = await user_client.post("/api/automation/schedules", json=payload)
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["frequency"] == "weekly"
    assert data["day_of_week"] == 1

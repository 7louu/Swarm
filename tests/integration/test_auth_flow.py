import pytest
from httpx import AsyncClient

from swarm.api.auth.config import get_auth_config


@pytest.mark.integration
async def test_signup_login_me_logout_round_trip(client: AsyncClient):
    cookie_name = get_auth_config().cookie_name

    signup = await client.post(
        "/api/auth/signup",
        json={"email": "newuser@example.com", "password": "Password123!"},
    )
    assert signup.status_code == 201, signup.text

    login = await client.post(
        "/api/auth/login",
        json={"email": "newuser@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    assert cookie_name in login.cookies

    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "newuser@example.com"

    logout = await client.post("/api/auth/logout")
    assert logout.status_code == 204
    client.cookies.delete(cookie_name)

    me_after = await client.get("/api/auth/me")
    assert me_after.status_code == 401


@pytest.mark.integration
async def test_login_rejects_wrong_password(client: AsyncClient, user):
    response = await client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "WrongPassword!"},
    )
    assert response.status_code == 401


@pytest.mark.integration
async def test_me_returns_role_and_identity(user_client: AsyncClient, user):
    response = await user_client.get("/api/auth/me")
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == user.email
    assert body["role"] == "user"

"""Tests for /api/integrations list, get, disconnect."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.auth.security import create_access_token, hash_password
from swarm.database.models.hubspot_credential import HubspotCredential
from swarm.database.models.jira_credential import JiraCredential
from swarm.database.models.linkedin_credential import LinkedinCredential
from swarm.database.models.user import User, UserRole

TEST_SECRET = "a" * 32
_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user() -> User:
    return User(
        id=uuid.uuid4(),
        email="user@example.com",
        password_hash=hash_password("testpassword"),
        display_name=None,
        role=UserRole.USER,
        is_active=True,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_token(user: User) -> str:
    return create_access_token(str(user.id), user.role.value)


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _mock_session(
    user: User,
    linkedin_cred: LinkedinCredential | None,
    hubspot_cred: HubspotCredential | None = None,
    jira_cred: JiraCredential | None = None,
) -> AsyncMock:
    """First execute() resolves the auth user; subsequent ones resolve
    linkedin, hubspot, and jira credential lookups from the integrations route."""
    auth_result = MagicMock()
    auth_result.scalars.return_value.first.return_value = user

    linkedin_result = MagicMock()
    linkedin_result.scalars.return_value.first.return_value = linkedin_cred

    hubspot_result = MagicMock()
    hubspot_result.scalars.return_value.first.return_value = hubspot_cred

    jira_result = MagicMock()
    jira_result.scalars.return_value.first.return_value = jira_cred

    session = AsyncMock()
    session.execute = AsyncMock(
        side_effect=[
            auth_result,
            linkedin_result,
            hubspot_result,
            jira_result,
            linkedin_result,
            hubspot_result,
            jira_result,
        ]
    )
    session.commit = AsyncMock()
    return session


def _build_app() -> FastAPI:
    from swarm.api.routes.integrations import router

    app = FastAPI()
    app.include_router(router, prefix="/api")
    return app


@pytest.fixture(autouse=True)
def _mock_auth_config(monkeypatch):
    monkeypatch.setenv("SWARM_JWT_SECRET_KEY", TEST_SECRET)
    from swarm.api.auth.config import get_auth_config

    get_auth_config.cache_clear()


@pytest.mark.asyncio
async def test_list_requires_auth():
    from swarm.database.session import get_session

    app = _build_app()
    app.dependency_overrides[get_session] = lambda: AsyncMock()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/api/integrations")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_list_returns_all_providers_with_connection_state():
    from swarm.database.session import get_session

    user = _make_user()
    session = _mock_session(user, linkedin_cred=None)

    app = _build_app()
    app.dependency_overrides[get_session] = lambda: session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/api/integrations", headers=_auth_header(_make_token(user)))

    assert r.status_code == 200
    body = r.json()
    ids = {i["id"] for i in body["integrations"]}
    # Registry must expose the six seeded providers.
    assert {"linkedin", "gmail", "slack", "hubspot", "notion", "google_calendar"} <= ids
    linkedin = next(i for i in body["integrations"] if i["id"] == "linkedin")
    assert linkedin["status"] == "live"
    assert linkedin["connection"]["connected"] is False


@pytest.mark.asyncio
async def test_list_reports_linkedin_connected_when_credential_active():
    from swarm.database.session import get_session

    user = _make_user()
    cred = LinkedinCredential(
        id=uuid.uuid4(),
        user_id=user.id,
        linkedin_user_id="sub-123",
        linkedin_username="Test User",
        access_token="tok",
        refresh_token=None,
        token_expires_at=_NOW,
        is_active=True,
        created_at=_NOW,
        updated_at=_NOW,
    )
    session = _mock_session(user, linkedin_cred=cred)

    app = _build_app()
    app.dependency_overrides[get_session] = lambda: session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get("/api/integrations", headers=_auth_header(_make_token(user)))

    assert r.status_code == 200
    body = r.json()
    linkedin = next(i for i in body["integrations"] if i["id"] == "linkedin")
    assert linkedin["connection"]["connected"] is True
    assert linkedin["connection"]["account_name"] == "Test User"


@pytest.mark.asyncio
async def test_get_unknown_provider_returns_404():
    from swarm.database.session import get_session

    user = _make_user()
    session = _mock_session(user, linkedin_cred=None)

    app = _build_app()
    app.dependency_overrides[get_session] = lambda: session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get(
            "/api/integrations/does-not-exist",
            headers=_auth_header(_make_token(user)),
        )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_disconnect_linkedin_commits_update():
    from swarm.database.session import get_session

    user = _make_user()
    session = _mock_session(user, linkedin_cred=None)

    app = _build_app()
    app.dependency_overrides[get_session] = lambda: session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.delete(
            "/api/integrations/linkedin",
            headers=_auth_header(_make_token(user)),
        )
    assert r.status_code == 204
    session.commit.assert_awaited()

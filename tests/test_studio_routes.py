from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from swarm.api.routes.studio import router as studio_router
from swarm.database.models.user import AuthProvider, User, UserRole
from swarm.database.models.user_agent_preference import TonePreset, UserAgentPreference
from swarm.database.models.user_skill import UserSkill

_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user(role: UserRole = UserRole.USER) -> User:
    return User(
        id=uuid.uuid4(),
        email="user@example.com",
        password_hash="hash",
        display_name="Test User",
        role=role,
        is_active=True,
        email_verified=True,
        auth_provider=AuthProvider.LOCAL,
        avatar_seed="seed",
        avatar_style="avataaars",
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_pref(user_id: uuid.UUID, agent_name: str = "tech_support") -> UserAgentPreference:
    return UserAgentPreference(
        id=uuid.uuid4(),
        user_id=user_id,
        agent_name=agent_name,
        tone_preset=TonePreset.CONCISE,
        custom_instructions="Always use bullet points.",
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_skill(user_id: uuid.UUID, trigger: str = "pitch") -> UserSkill:
    return UserSkill(
        id=uuid.uuid4(),
        user_id=user_id,
        trigger=trigger,
        title="My Pitch",
        content="Here is our company pitch...",
        created_at=_NOW,
        updated_at=_NOW,
    )


def _build_app() -> FastAPI:
    app = FastAPI()
    app.include_router(studio_router, prefix="/api")
    return app


def _override_deps(app: FastAPI, session, current_user: User) -> None:
    from swarm.api.auth.dependencies import get_current_user
    from swarm.database.session import get_session as db_get_session

    async def _fake_session():
        yield session

    app.dependency_overrides[db_get_session] = _fake_session
    app.dependency_overrides[get_current_user] = lambda: current_user


def _mock_result(
    *,
    scalar_one_or_none=None,
    scalars_all: list | None = None,
    scalar_one=None,
):
    m = MagicMock()
    m.scalar_one_or_none.return_value = scalar_one_or_none
    m.scalar_one.return_value = scalar_one if scalar_one is not None else 0
    scalars = MagicMock()
    scalars.all.return_value = scalars_all or []
    m.scalars.return_value = scalars
    return m


# ---------------------------------------------------------------------------
# GET /api/studio/preferences
# ---------------------------------------------------------------------------
class TestListPreferences:
    @pytest.mark.asyncio
    async def test_returns_all_four_agents_when_no_rows(self):
        user = _make_user()
        session = AsyncMock()
        session.execute.return_value = _mock_result(scalars_all=[])

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/studio/preferences")

        assert resp.status_code == 200
        data = resp.json()
        names = {p["agent_name"] for p in data["preferences"]}
        assert names == {"tech_support", "sales", "project_manager", "marketing"}

    @pytest.mark.asyncio
    async def test_returns_existing_preference_with_data(self):
        user = _make_user()
        pref = _make_pref(user.id, "tech_support")
        session = AsyncMock()
        session.execute.return_value = _mock_result(scalars_all=[pref])

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/studio/preferences")

        assert resp.status_code == 200
        prefs = resp.json()["preferences"]
        tech = next(p for p in prefs if p["agent_name"] == "tech_support")
        assert tech["tone_preset"] == "concise"
        assert tech["custom_instructions"] == "Always use bullet points."


# ---------------------------------------------------------------------------
# PATCH /api/studio/preferences/{agent_name}
# ---------------------------------------------------------------------------
class TestUpsertPreference:
    @pytest.mark.asyncio
    async def test_creates_new_preference(self):
        user = _make_user()
        session = AsyncMock()
        # First execute = scalar_one_or_none (existing pref lookup) -> None
        created_pref = _make_pref(user.id, "sales")
        created_pref.tone_preset = TonePreset.FORMAL
        created_pref.custom_instructions = None

        session.execute.return_value = _mock_result(scalar_one_or_none=None)

        captured = {}

        async def _refresh(obj):
            obj.__dict__.update({"tone_preset": TonePreset.FORMAL, "custom_instructions": None})
            captured["pref"] = obj

        session.refresh = _refresh

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.patch(
                "/api/studio/preferences/sales",
                json={"tone_preset": "formal"},
            )

        assert resp.status_code == 200
        session.add.assert_called_once()
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_invalid_agent_name_returns_422(self):
        user = _make_user()
        session = AsyncMock()
        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.patch(
                "/api/studio/preferences/unknown_agent",
                json={"tone_preset": "formal"},
            )

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_custom_instructions_too_long_returns_422(self):
        user = _make_user()
        session = AsyncMock()
        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.patch(
                "/api/studio/preferences/tech_support",
                json={"custom_instructions": "x" * 501},
            )

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_no_fields_returns_422(self):
        user = _make_user()
        session = AsyncMock()
        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.patch("/api/studio/preferences/tech_support", json={})

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_updates_existing_preference(self):
        user = _make_user()
        existing = _make_pref(user.id, "marketing")
        session = AsyncMock()
        session.execute.return_value = _mock_result(scalar_one_or_none=existing)

        async def _refresh(obj):
            pass

        session.refresh = _refresh

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.patch(
                "/api/studio/preferences/marketing",
                json={"tone_preset": "detailed", "custom_instructions": "Focus on LinkedIn."},
            )

        assert resp.status_code == 200
        assert existing.tone_preset == TonePreset.DETAILED
        assert existing.custom_instructions == "Focus on LinkedIn."


# ---------------------------------------------------------------------------
# GET /api/studio/skills
# ---------------------------------------------------------------------------
class TestListSkills:
    @pytest.mark.asyncio
    async def test_returns_empty_list(self):
        user = _make_user()
        session = AsyncMock()
        session.execute.return_value = _mock_result(scalars_all=[])

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/studio/skills")

        assert resp.status_code == 200
        assert resp.json() == {"skills": [], "total": 0}

    @pytest.mark.asyncio
    async def test_returns_skills(self):
        user = _make_user()
        skill = _make_skill(user.id, "pitch")
        session = AsyncMock()
        session.execute.return_value = _mock_result(scalars_all=[skill])

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/studio/skills")

        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["skills"][0]["trigger"] == "pitch"


# ---------------------------------------------------------------------------
# POST /api/studio/skills
# ---------------------------------------------------------------------------
class TestCreateSkill:
    @pytest.mark.asyncio
    async def test_creates_skill_successfully(self):
        user = _make_user()
        session = AsyncMock()

        # First execute: advisory lock; second: count -> 0; third: duplicate check -> None
        lock_result = _mock_result()
        count_result = _mock_result(scalar_one=0)
        dup_result = _mock_result(scalar_one_or_none=None)
        session.execute.side_effect = [lock_result, count_result, dup_result]

        new_skill = _make_skill(user.id, "intro")

        async def _refresh(obj):
            obj.__dict__.update(
                {
                    "id": new_skill.id,
                    "created_at": _NOW,
                    "updated_at": _NOW,
                }
            )

        session.refresh = _refresh

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/studio/skills",
                json={"trigger": "intro", "title": "My Intro", "content": "Hi, I'm..."},
            )

        assert resp.status_code == 201
        session.add.assert_called_once()
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_invalid_trigger_slug_returns_422(self):
        user = _make_user()
        session = AsyncMock()
        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/studio/skills",
                json={"trigger": "My Skill!", "title": "Bad", "content": "content"},
            )

        assert resp.status_code == 422

    @pytest.mark.asyncio
    async def test_cap_at_20_skills_returns_422(self):
        user = _make_user()
        session = AsyncMock()
        session.execute.return_value = _mock_result(scalar_one=20)

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/studio/skills",
                json={"trigger": "new-skill", "title": "Overflow", "content": "x"},
            )

        assert resp.status_code == 422
        assert "20" in resp.json()["detail"]

    @pytest.mark.asyncio
    async def test_duplicate_trigger_returns_409(self):
        user = _make_user()
        session = AsyncMock()
        existing_skill = _make_skill(user.id, "pitch")

        lock_result = _mock_result()
        count_result = _mock_result(scalar_one=1)
        dup_result = _mock_result(scalar_one_or_none=existing_skill)
        session.execute.side_effect = [lock_result, count_result, dup_result]

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(
                "/api/studio/skills",
                json={"trigger": "pitch", "title": "Duplicate", "content": "content"},
            )

        assert resp.status_code == 409


# ---------------------------------------------------------------------------
# PATCH /api/studio/skills/{skill_id}
# ---------------------------------------------------------------------------
class TestUpdateSkill:
    @pytest.mark.asyncio
    async def test_updates_skill_successfully(self):
        user = _make_user()
        skill = _make_skill(user.id, "old-trigger")
        session = AsyncMock()

        # First execute: fetch skill -> skill; second: duplicate check -> None
        fetch_result = _mock_result(scalar_one_or_none=skill)
        dup_result = _mock_result(scalar_one_or_none=None)
        session.execute.side_effect = [fetch_result, dup_result]

        async def _refresh(obj):
            pass

        session.refresh = _refresh

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.patch(
                f"/api/studio/skills/{skill.id}",
                json={"trigger": "new-trigger", "title": "Updated"},
            )

        assert resp.status_code == 200
        assert skill.trigger == "new-trigger"
        assert skill.title == "Updated"

    @pytest.mark.asyncio
    async def test_wrong_owner_returns_404(self):
        user = _make_user()
        other_skill = _make_skill(uuid.uuid4(), "pitch")  # different owner
        session = AsyncMock()
        session.execute.return_value = _mock_result(scalar_one_or_none=other_skill)

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.patch(
                f"/api/studio/skills/{other_skill.id}",
                json={"title": "Hack"},
            )

        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# DELETE /api/studio/skills/{skill_id}
# ---------------------------------------------------------------------------
class TestDeleteSkill:
    @pytest.mark.asyncio
    async def test_deletes_own_skill(self):
        user = _make_user()
        skill = _make_skill(user.id)
        session = AsyncMock()
        session.execute.return_value = _mock_result(scalar_one_or_none=skill)

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.delete(f"/api/studio/skills/{skill.id}")

        assert resp.status_code == 204
        session.delete.assert_awaited_once_with(skill)
        session.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_not_found_returns_404(self):
        user = _make_user()
        session = AsyncMock()
        session.execute.return_value = _mock_result(scalar_one_or_none=None)

        app = _build_app()
        _override_deps(app, session, user)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.delete(f"/api/studio/skills/{uuid.uuid4()}")

        assert resp.status_code == 404

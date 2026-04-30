"""Tests for feature flag service, admin API, and router integration."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import HumanMessage

from swarm.agents.graph import unknown_handler_node
from swarm.agents.router_agent import router_agent_node
from swarm.agents.state import AgentState
from swarm.api.routes.feature_flags import router as feature_flags_router
from swarm.api.services.feature_flags import (
    AGENT_FLAG_KEYS,
    CLASSIFICATION_TO_FLAG,
    FeatureFlagService,
)
from swarm.database.models.feature_flag import FeatureFlag
from swarm.database.models.user import User, UserRole

_NOW = datetime.now(timezone.utc).replace(tzinfo=None)


def _make_user(role=UserRole.SUPER_ADMIN, email="boss@example.com") -> User:
    return User(
        id=uuid.uuid4(),
        email=email,
        password_hash=None,
        display_name=None,
        role=role,
        is_active=True,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_flag(key: str, enabled: bool = True, description: str = "") -> FeatureFlag:
    return FeatureFlag(
        key=key,
        enabled=enabled,
        description=description,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _make_state(**overrides) -> AgentState:
    defaults: AgentState = {
        "messages": [HumanMessage(content="Hello")],
        "current_agent": "router",
        "classification": "unknown",
        "session_id": "test-session",
        "transfer_requested": False,
        "classification_confidence": 0.0,
        "transfer_count": 0,
        "disabled_agent": None,
    }
    defaults.update(overrides)
    return defaults


class _FakeSessionCtx:
    def __init__(self, session):
        self._session = session

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *args):
        return False


def _make_session_factory(flags: list[FeatureFlag]):
    session = AsyncMock()
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = flags
    scalars_mock.scalar_one_or_none.return_value = flags[0] if flags else None

    result_mock = MagicMock()
    result_mock.scalars.return_value = scalars_mock
    result_mock.scalar_one_or_none.return_value = flags[0] if flags else None

    session.execute.return_value = result_mock
    session.add = MagicMock()

    async def _fake_refresh(obj):
        return None

    session.refresh = _fake_refresh

    def factory():
        return _FakeSessionCtx(session)

    return factory, session


# ---------------------------------------------------------------------------
# FeatureFlagService
# ---------------------------------------------------------------------------
class TestFeatureFlagService:
    @pytest.mark.asyncio
    async def test_constants_cover_four_agents(self):
        assert set(AGENT_FLAG_KEYS) == {
            "agent_tech_support",
            "agent_sales",
            "agent_project_manager",
            "agent_marketing",
        }
        assert CLASSIFICATION_TO_FLAG["tech_support"] == "agent_tech_support"
        assert CLASSIFICATION_TO_FLAG["sales"] == "agent_sales"
        assert CLASSIFICATION_TO_FLAG["project_management"] == "agent_project_manager"
        assert CLASSIFICATION_TO_FLAG["marketing"] == "agent_marketing"

    @pytest.mark.asyncio
    async def test_get_all_loads_from_db(self):
        flags = [_make_flag(key, enabled=True) for key in AGENT_FLAG_KEYS]
        factory, _ = _make_session_factory(flags)
        service = FeatureFlagService(session_factory=factory, cache_ttl_seconds=60)

        result = await service.get_all()

        assert result == {key: True for key in AGENT_FLAG_KEYS}

    @pytest.mark.asyncio
    async def test_is_enabled_defaults_true_for_missing_key(self):
        factory, _ = _make_session_factory([])
        service = FeatureFlagService(session_factory=factory, cache_ttl_seconds=60)

        assert await service.is_enabled("agent_sales") is True

    @pytest.mark.asyncio
    async def test_is_enabled_returns_false_when_disabled(self):
        flags = [_make_flag("agent_sales", enabled=False)]
        factory, _ = _make_session_factory(flags)
        service = FeatureFlagService(session_factory=factory, cache_ttl_seconds=60)

        assert await service.is_enabled("agent_sales") is False

    @pytest.mark.asyncio
    async def test_cache_hits_skip_db(self):
        flags = [_make_flag("agent_sales", enabled=True)]
        factory, session = _make_session_factory(flags)
        service = FeatureFlagService(session_factory=factory, cache_ttl_seconds=60)

        await service.get_all()
        await service.get_all()
        await service.get_all()

        assert session.execute.await_count == 1

    @pytest.mark.asyncio
    async def test_invalidate_cache_forces_reload(self):
        flags = [_make_flag("agent_sales", enabled=True)]
        factory, session = _make_session_factory(flags)
        service = FeatureFlagService(session_factory=factory, cache_ttl_seconds=60)

        await service.get_all()
        service.invalidate_cache()
        await service.get_all()

        assert session.execute.await_count == 2


# ---------------------------------------------------------------------------
# unknown_handler_node — disabled agent message
# ---------------------------------------------------------------------------
class TestUnknownHandlerDisabledMessage:
    @pytest.mark.asyncio
    async def test_disabled_agent_message_for_sales(self):
        state = _make_state(disabled_agent="sales")
        result = await unknown_handler_node(state, config={"configurable": {}})

        assert result["current_agent"] == "unknown_handler"
        assert len(result["messages"]) == 1
        assert "sales agent is currently unavailable" in result["messages"][0].content
        assert result["disabled_agent"] is None

    @pytest.mark.asyncio
    async def test_disabled_agent_message_for_tech_support(self):
        state = _make_state(disabled_agent="tech_support")
        result = await unknown_handler_node(state, config={"configurable": {}})

        assert "tech support agent is currently unavailable" in result["messages"][0].content

    @pytest.mark.asyncio
    async def test_disabled_agent_stamped_on_message_metadata(self):
        # The chat bubble in the UI relies on additional_kwargs.disabled_agent
        # to render the original persona's avatar/handle with an Unavailable
        # badge. Project management classification must be normalized to the
        # canonical agent name (project_manager).
        state = _make_state(disabled_agent="project_management")
        result = await unknown_handler_node(state, config={"configurable": {}})

        msg = result["messages"][0]
        assert msg.additional_kwargs.get("disabled_agent") == "project_manager"

    @pytest.mark.asyncio
    async def test_falls_back_to_generic_when_no_disabled_agent(self):
        state = _make_state()
        result = await unknown_handler_node(state, config={"configurable": {}})

        assert "rephrase" in result["messages"][0].content.lower()
        # No metadata stamp when nothing was actually disabled.
        assert result["messages"][0].additional_kwargs.get("disabled_agent") is None


# ---------------------------------------------------------------------------
# router_agent_node — flag-aware routing
# ---------------------------------------------------------------------------
def _make_router_llm(classification: str):
    """Return a mock LLM whose ainvoke yields a JSON response with the given classification."""
    from langchain_core.messages import AIMessage

    llm = MagicMock()
    llm.ainvoke = AsyncMock(
        return_value=AIMessage(content=f'{{"classification": "{classification}", "reasoning": "test stub"}}')
    )
    return llm


def _make_prompt_manager():
    pm = MagicMock()
    pm.get_system_prompt = MagicMock(return_value="stub system prompt")
    return pm


def _make_context_builder():
    cb = MagicMock()
    cb.build_router_context = MagicMock(return_value=MagicMock())
    return cb


def _make_router_config(feature_flag_service, classification: str = "tech_support"):
    """Build a minimal router config with mocked LLM/prompt/context dependencies."""
    return {
        "configurable": {
            "feature_flag_service": feature_flag_service,
            "router_llm": _make_router_llm(classification),
            "prompt_manager": _make_prompt_manager(),
            "context_builder": _make_context_builder(),
        }
    }


# Sample messages keyed by the expected classification each test wants the mocked LLM to emit.
_SAMPLE_MESSAGES: dict[str, str] = {
    "sales": "What is your pricing plan and can I get a demo?",
    "tech_support": "My deployment crashed and I'm getting a 500 error",
    "project_management": "What's the status of the sprint and the backlog?",
    "marketing": "Help me draft a LinkedIn post for the campaign",
}


class TestRouterFlagIntegration:
    @pytest.mark.asyncio
    async def test_enabled_agent_passes_through(self):
        service = MagicMock()
        service.is_enabled = AsyncMock(return_value=True)
        config = _make_router_config(service, classification="sales")
        state = _make_state(messages=[HumanMessage(content=_SAMPLE_MESSAGES["sales"])])

        result = await router_agent_node(state, config)

        assert result["classification"] == "sales"
        assert result["disabled_agent"] is None
        service.is_enabled.assert_awaited_once_with("agent_sales", default=True)

    @pytest.mark.asyncio
    async def test_disabled_agent_overridden_to_unknown(self):
        service = MagicMock()
        service.is_enabled = AsyncMock(return_value=False)
        config = _make_router_config(service, classification="marketing")
        state = _make_state(messages=[HumanMessage(content=_SAMPLE_MESSAGES["marketing"])])

        result = await router_agent_node(state, config)

        assert result["classification"] == "unknown"
        assert result["disabled_agent"] == "marketing"

    @pytest.mark.asyncio
    async def test_no_flag_service_passes_through(self):
        config = _make_router_config(feature_flag_service=None, classification="tech_support")
        state = _make_state(messages=[HumanMessage(content=_SAMPLE_MESSAGES["tech_support"])])

        result = await router_agent_node(state, config)

        assert result["classification"] == "tech_support"
        assert result["disabled_agent"] is None

    @pytest.mark.asyncio
    async def test_flag_lookup_error_fails_open(self):
        service = MagicMock()
        service.is_enabled = AsyncMock(side_effect=RuntimeError("db down"))
        config = _make_router_config(service, classification="sales")
        state = _make_state(messages=[HumanMessage(content=_SAMPLE_MESSAGES["sales"])])

        result = await router_agent_node(state, config)

        assert result["classification"] == "sales"
        assert result["disabled_agent"] is None


# ---------------------------------------------------------------------------
# Admin API — /api/admin/feature-flags
# ---------------------------------------------------------------------------
def _build_app() -> FastAPI:
    app = FastAPI()
    app.include_router(feature_flags_router, prefix="/api")
    return app


def _override_deps(app: FastAPI, session, current_user: User):
    from swarm.api.auth.dependencies import get_current_user, require_super_admin
    from swarm.database.session import get_session as db_get_session

    async def _fake_get_session():
        yield session

    app.dependency_overrides[db_get_session] = _fake_get_session
    app.dependency_overrides[require_super_admin] = lambda: current_user
    app.dependency_overrides[get_current_user] = lambda: current_user


class TestFeatureFlagAdminAPI:
    @pytest.mark.asyncio
    async def test_list_returns_all_flags(self):
        flags = [_make_flag(key, enabled=True, description=f"desc {key}") for key in AGENT_FLAG_KEYS]
        result_mock = MagicMock()
        result_mock.scalars.return_value.all.return_value = flags
        session = AsyncMock()
        session.execute.return_value = result_mock

        app = _build_app()
        super_admin = _make_user()
        _override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/admin/feature-flags")

        assert response.status_code == 200
        data = response.json()
        assert len(data["flags"]) == 4
        returned_keys = {f["key"] for f in data["flags"]}
        assert returned_keys == set(AGENT_FLAG_KEYS)

    @pytest.mark.asyncio
    async def test_patch_updates_flag(self):
        flag = _make_flag("agent_sales", enabled=True)
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = flag
        session = AsyncMock()
        session.execute.return_value = result_mock
        session.add = MagicMock()

        async def _fake_refresh(obj):
            return None

        session.refresh = _fake_refresh

        app = _build_app()
        app.state.feature_flag_service = MagicMock()
        app.state.feature_flag_service.invalidate_cache = MagicMock()
        super_admin = _make_user()
        _override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch(
                "/api/admin/feature-flags/agent_sales",
                json={"enabled": False},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["key"] == "agent_sales"
        assert data["enabled"] is False
        assert flag.enabled is False
        session.commit.assert_awaited_once()
        app.state.feature_flag_service.invalidate_cache.assert_called_once()

    @pytest.mark.asyncio
    async def test_patch_unknown_flag_returns_404(self):
        session = AsyncMock()

        app = _build_app()
        super_admin = _make_user()
        _override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch(
                "/api/admin/feature-flags/agent_unknown",
                json={"enabled": False},
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_patch_missing_flag_row_returns_404(self):
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        session = AsyncMock()
        session.execute.return_value = result_mock

        app = _build_app()
        super_admin = _make_user()
        _override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch(
                "/api/admin/feature-flags/agent_sales",
                json={"enabled": False},
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_non_super_admin_forbidden(self):
        from swarm.api.auth.dependencies import require_super_admin

        session = AsyncMock()
        app = _build_app()

        async def _deny():
            from fastapi import HTTPException

            raise HTTPException(status_code=403, detail="Super admin required")

        async def _fake_get_session():
            yield session

        from swarm.database.session import get_session as db_get_session

        app.dependency_overrides[db_get_session] = _fake_get_session
        app.dependency_overrides[require_super_admin] = _deny

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.get("/api/admin/feature-flags")

        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_patch_writes_audit_row_on_toggle(self):
        from swarm.database.models.audit_log import AuditLog

        flag = _make_flag("agent_sales", enabled=True)
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = flag
        session = AsyncMock()
        session.execute.return_value = result_mock
        session.add = MagicMock()

        async def _fake_refresh(obj):
            return None

        session.refresh = _fake_refresh

        app = _build_app()
        app.state.feature_flag_service = MagicMock()
        app.state.feature_flag_service.invalidate_cache = MagicMock()
        super_admin = _make_user()
        _override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch(
                "/api/admin/feature-flags/agent_sales",
                json={"enabled": False},
            )

        assert response.status_code == 200
        audit_rows = [c.args[0] for c in session.add.call_args_list if isinstance(c.args[0], AuditLog)]
        assert len(audit_rows) == 1
        row = audit_rows[0]
        assert row.action == "flag.toggle"
        assert row.entity_type == "feature_flag"
        assert row.actor_id == super_admin.id
        assert row.audit_metadata == {"key": "agent_sales", "from": True, "to": False}

    @pytest.mark.asyncio
    async def test_patch_skips_audit_when_value_unchanged(self):
        from swarm.database.models.audit_log import AuditLog

        flag = _make_flag("agent_sales", enabled=True)
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = flag
        session = AsyncMock()
        session.execute.return_value = result_mock
        session.add = MagicMock()

        async def _fake_refresh(obj):
            return None

        session.refresh = _fake_refresh

        app = _build_app()
        app.state.feature_flag_service = MagicMock()
        app.state.feature_flag_service.invalidate_cache = MagicMock()
        super_admin = _make_user()
        _override_deps(app, session, super_admin)

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            response = await ac.patch(
                "/api/admin/feature-flags/agent_sales",
                json={"enabled": True},
            )

        assert response.status_code == 200
        audit_rows = [c.args[0] for c in session.add.call_args_list if isinstance(c.args[0], AuditLog)]
        assert audit_rows == []

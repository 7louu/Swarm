from unittest.mock import MagicMock

import pytest

from swarm.prompts.context import (
    ProjectManagerContext,
    RouterContext,
    TechSupportContext,
)
from swarm.prompts.context_builder import ContextBuilder


@pytest.fixture
def context_builder(tmp_path):
    system_dir = tmp_path / "system"
    system_dir.mkdir()
    mock_loader = MagicMock()
    return ContextBuilder(knowledge_loader=mock_loader, templates_dir=str(tmp_path))


class TestGetSystemPrompt:
    def test_renders_template_with_context_vars(self, context_builder, tmp_path):
        (tmp_path / "system" / "test_agent.txt").write_text("Hello {agent_name}!")
        ctx = TechSupportContext(agent_name="Bot")
        result = context_builder.get_system_prompt("test_agent", ctx)
        assert result == "Hello Bot!"

    def test_caches_template_after_first_load(self, context_builder, tmp_path):
        (tmp_path / "system" / "cached.txt").write_text("original")
        ctx = TechSupportContext(agent_name="Bot")
        context_builder.get_system_prompt("cached", ctx)
        # Overwrite the file — cached version must be returned
        (tmp_path / "system" / "cached.txt").write_text("changed")
        result = context_builder.get_system_prompt("cached", ctx)
        assert "original" in result

    def test_raises_for_missing_template(self, context_builder):
        ctx = TechSupportContext(agent_name="Bot")
        with pytest.raises(FileNotFoundError, match="nonexistent"):
            context_builder.get_system_prompt("nonexistent", ctx)

    def test_raises_when_no_templates_dir(self):
        cb = ContextBuilder(knowledge_loader=MagicMock())
        with pytest.raises(RuntimeError, match="templates_dir"):
            cb.get_system_prompt("router", RouterContext())


class TestGetSystemPromptIntegration:
    """Exercises get_system_prompt against the real .txt templates on disk."""

    @pytest.fixture
    def real_cb(self):
        mock_loader = MagicMock()
        return ContextBuilder(knowledge_loader=mock_loader, templates_dir="src/swarm/prompts")

    def test_sales_template_renders(self, real_cb):
        ctx = real_cb.build_sales_context(knowledge_override="")
        result = real_cb.get_system_prompt("sales", ctx)
        assert "Nathalie ROCHE" in result
        assert "Ask Innovation" in result
        assert len(result) > 100

    def test_router_template_renders(self, real_cb):
        ctx = RouterContext(
            user_message="My app keeps crashing after the update.",
            conversation_summary="User previously reported slow performance.",
        )
        result = real_cb.get_system_prompt("router", ctx)
        assert "My app keeps crashing after the update." in result
        assert "User previously reported slow performance." in result
        assert "tech_support" in result
        assert "project_management" in result

    def test_tech_support_template_renders(self, real_cb):
        ctx = TechSupportContext(
            agent_name="Clement SAMSON",
            knowledge_base="## FAQ\nRestart the service to fix error 503.",
        )
        result = real_cb.get_system_prompt("tech_support", ctx)
        assert "Clement SAMSON" in result
        assert "Restart the service to fix error 503." in result
        assert "Information Gathering" in result

    def test_project_manager_template_renders(self, real_cb):
        ctx = ProjectManagerContext(
            agent_name="Eva MARCHAL",
            knowledge_base="## Projects\nQ3 website redesign - on track.",
        )
        result = real_cb.get_system_prompt("project_manager", ctx)
        assert "Eva MARCHAL" in result
        assert "Q3 website redesign - on track." in result
        assert "Understand the Request" in result

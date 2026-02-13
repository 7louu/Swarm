# tests/test_prompt_manager.py
import pytest
from dataclasses import dataclass
from typing import Optional
from swarm.prompts.prompt_manager import PromptManager
from swarm.prompts.context import PromptContext, SalesContext, CommunicationStyle, ProspectInformation


# --- Fixtures ---

@pytest.fixture
def tmp_templates_dir(tmp_path):
    """Creates a temporary 'system' directory with a test template."""
    system_dir = tmp_path / "system"
    system_dir.mkdir()
    return tmp_path


@pytest.fixture
def simple_template(tmp_templates_dir):
    """Creates a simple template with flat variables."""
    template = tmp_templates_dir / "system" / "simple.txt"
    template.write_text("Hello {agent_name}, welcome to {company}.")
    return tmp_templates_dir


@pytest.fixture
def nested_template(tmp_templates_dir):
    """Creates a template with dot-notation variables for nested dataclasses."""
    template = tmp_templates_dir / "system" / "nested.txt"
    template.write_text("Tone: {communication_style.tone}, Rule: {communication_style.rule}")
    return tmp_templates_dir


@pytest.fixture
def sales_template(tmp_templates_dir):
    """Creates a minimal sales template matching SalesContext fields."""
    template = tmp_templates_dir / "system" / "sales.txt"
    template.write_text(
        "You are {agent_name}, a {persona} at {company_name}.\n"
        "Tone: {communication_style.tone}\n"
        "Rule: {communication_style.rule}\n"
        "Platform: {platform}\n"
        "Prospect: {prospect.name}"
    )
    return tmp_templates_dir


# --- Helper contexts ---

@dataclass
class SimpleContext(PromptContext):
    company: str = ""


@dataclass
class NestedContext(PromptContext):
    communication_style: Optional[CommunicationStyle] = None


# --- Tests: _load_template ---

class TestLoadTemplate:

    def test_loads_existing_template(self, simple_template):
        pm = PromptManager(templates_dir=str(simple_template))
        result = pm._load_template("simple")
        assert result == "Hello {agent_name}, welcome to {company}."

    def test_raises_on_missing_template(self, tmp_templates_dir):
        pm = PromptManager(templates_dir=str(tmp_templates_dir))
        with pytest.raises(FileNotFoundError, match="nonexistent"):
            pm._load_template("nonexistent")

    def test_caches_after_first_load(self, simple_template):
        pm = PromptManager(templates_dir=str(simple_template))
        pm._load_template("simple")
        assert "simple" in pm.cache

        # Modify the file — should still return cached version
        (simple_template / "system" / "simple.txt").write_text("CHANGED")
        result = pm._load_template("simple")
        assert result == "Hello {agent_name}, welcome to {company}."

# --- Tests: get_system_prompt ---

class TestGetSystemPrompt:

    def test_renders_flat_variables(self, simple_template):
        pm = PromptManager(templates_dir=str(simple_template))
        ctx = SimpleContext(agent_name="TestBot", company="Acme")
        result = pm.get_system_prompt("simple", ctx)
        assert result == "Hello TestBot, welcome to Acme."

    def test_renders_nested_variables(self, nested_template):
        pm = PromptManager(templates_dir=str(nested_template))
        ctx = NestedContext(
            agent_name="Bot",
            communication_style=CommunicationStyle(tone="friendly", rule="be helpful")
        )
        result = pm.get_system_prompt("nested", ctx)
        assert result == "Tone: friendly, Rule: be helpful"

    def test_renders_sales_context(self, sales_template):
        pm = PromptManager(templates_dir=str(sales_template))
        ctx = SalesContext(
            agent_name="Eva",
            persona="COO",
            company_name="TestCorp",
            communication_style=CommunicationStyle(tone="warm", rule="give value"),
            platform="LinkedIn",
            product_name="Widget",
            target_audience="CTOs",
            unique_selling_points="fast",
            sector="tech",
            prospect=ProspectInformation(name="John")
        )
        result = pm.get_system_prompt("sales", ctx)
        assert "Eva" in result
        assert "COO" in result
        assert "TestCorp" in result
        assert "warm" in result
        assert "give value" in result
        assert "LinkedIn" in result
        assert "John" in result


# --- Tests: SalesContext.from_defaults ---

class TestSalesContextFromDefaults:

    def test_returns_sales_context_instance(self):
        ctx = SalesContext.from_defaults()
        assert isinstance(ctx, SalesContext)

    def test_has_expected_agent_name(self):
        ctx = SalesContext.from_defaults()
        assert ctx.agent_name == "Eva Marchal"

    def test_has_communication_style(self):
        ctx = SalesContext.from_defaults()
        assert isinstance(ctx.communication_style, CommunicationStyle)
        assert ctx.communication_style.tone != ""

    def test_has_prospect(self):
        ctx = SalesContext.from_defaults()
        assert isinstance(ctx.prospect, ProspectInformation)


# --- Tests: Integration with real sales.txt ---

class TestIntegrationWithRealTemplate:

    def test_real_sales_template_renders_without_error(self):
        """Ensures from_defaults() + the actual sales.txt don't produce a KeyError."""
        pm = PromptManager(templates_dir="src/swarm/prompts")
        ctx = SalesContext.from_defaults()
        result = pm.get_system_prompt("sales", ctx)
        assert "Eva Marchal" in result
        assert "Ask Innovation" in result
        assert len(result) > 100
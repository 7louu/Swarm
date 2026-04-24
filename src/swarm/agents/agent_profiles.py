from dataclasses import dataclass


@dataclass(frozen=True)
class AgentProfile:
    name: str
    first_name: str
    role: str
    accent_hex: str
    domain: str
    tool_getter: str  # ToolRegistry describe_* method name
    capabilities: list[str]
    example_tasks: list[str]
    sample_prompts: list[str]


AGENT_PROFILES: list[AgentProfile] = [
    AgentProfile(
        name="tech_support",
        first_name="Clement",
        role="Chief Technology Officer",
        accent_hex="#A78BFA",
        domain="support",
        tool_getter="describe_tech_support_tools",
        capabilities=[
            "Triage support tickets and propose fixes",
            "Search internal tech knowledge base for solutions",
            "Escalate urgent issues and track resolution",
        ],
        example_tasks=[
            "Open a ticket: charging station 42 is offline",
            "Find documented fixes for RFID reader errors",
            "Escalate ticket #128 to urgent",
        ],
        sample_prompts=[
            "A user reports their charger is stuck on 'authorizing'. What do we do?",
            "List all open tickets assigned to me.",
            "Search the knowledge base for OCPP handshake errors.",
        ],
    ),
    AgentProfile(
        name="sales",
        first_name="Nathalie",
        role="Sales Specialist",
        accent_hex="#10B981",
        domain="sales",
        tool_getter="describe_sales_tools",
        capabilities=[
            "Capture and qualify new leads from any channel",
            "Update lead status and notes as deals progress",
            "Surface sales playbook guidance from the knowledge base",
        ],
        example_tasks=[
            "Create a lead: Acme Corp, contact Jane Doe",
            "Mark lead #17 as qualified",
            "Summarize our discovery-call questions",
        ],
        sample_prompts=[
            "New inbound: a fleet manager at Acme wants pricing for 20 chargers.",
            "Qualify lead #17 — they confirmed a budget and timeline.",
            "What's our positioning against competitor X?",
        ],
    ),
    AgentProfile(
        name="project_manager",
        first_name="Eva",
        role="Chief Operation Officer",
        accent_hex="#F59E0B",
        domain="projects",
        tool_getter="describe_pm_tools",
        capabilities=[
            "Create projects and break them into actionable tasks",
            "Assign owners, due dates, and priorities",
            "Track status across tasks and projects",
        ],
        example_tasks=[
            "Start a project: Q3 rollout for client Beta",
            "Add three tasks to project #4",
            "List everything assigned to me this week",
        ],
        sample_prompts=[
            "Spin up a project for the Beta client rollout with 3 initial tasks.",
            "Mark task #9 as in progress and note the blocker.",
            "What's still open in project 'Q3 rollout'?",
        ],
    ),
    AgentProfile(
        name="marketing",
        first_name="Julie",
        role="Marketing Specialist",
        accent_hex="#F43F5E",
        domain="marketing",
        tool_getter="describe_marketing_tools",
        capabilities=[
            "Draft on-brand LinkedIn posts aligned with content pillars",
            "Approve or revise drafts and schedule publication",
            "Publish approved content to your connected LinkedIn account",
        ],
        example_tasks=[
            "Draft a LinkedIn post about our new fast-charging hub",
            "Approve draft #12 and schedule it for Tuesday 9am",
            "Publish draft #12 now",
        ],
        sample_prompts=[
            "Write a LinkedIn draft celebrating our 1,000th installed charger.",
            "Approve draft #12 and create a schedule for Tuesday 9am.",
            "Publish the latest approved product update.",
        ],
    ),
]

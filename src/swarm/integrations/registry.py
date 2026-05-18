"""
Adding a new integration = add one entry here (and, if live, add the
corresponding OAuth/API-key route + credential model).
"""

from dataclasses import dataclass, field
from enum import Enum


class IntegrationStatus(str, Enum):
    LIVE = "live"
    COMING_SOON = "coming_soon"


class IntegrationCategory(str, Enum):
    SOCIAL = "social"
    COMMUNICATION = "communication"
    CRM = "crm"
    PRODUCTIVITY = "productivity"
    CALENDAR = "calendar"


class IntegrationAuthType(str, Enum):
    OAUTH2 = "oauth2"
    API_KEY = "api_key"
    NONE = "none"


@dataclass(frozen=True)
class IntegrationProvider:
    """Static metadata for a single third-party integration."""

    id: str
    name: str
    category: IntegrationCategory
    status: IntegrationStatus
    auth_type: IntegrationAuthType
    description: str
    logo_slug: str
    scopes: list[str] = field(default_factory=list)
    docs_url: str | None = None


_PROVIDERS: list[IntegrationProvider] = [
    IntegrationProvider(
        id="linkedin",
        name="LinkedIn",
        category=IntegrationCategory.SOCIAL,
        status=IntegrationStatus.LIVE,
        auth_type=IntegrationAuthType.OAUTH2,
        description="Let the marketing agent publish approved drafts to your LinkedIn profile.",
        logo_slug="linkedin",
        scopes=["openid", "profile", "w_member_social"],
        docs_url="https://learn.microsoft.com/en-us/linkedin/",
    ),
    IntegrationProvider(
        id="gmail",
        name="Gmail",
        category=IntegrationCategory.COMMUNICATION,
        status=IntegrationStatus.COMING_SOON,
        auth_type=IntegrationAuthType.OAUTH2,
        description="Read and draft emails with the support and sales agents.",
        logo_slug="gmail",
    ),
    IntegrationProvider(
        id="slack",
        name="Slack",
        category=IntegrationCategory.COMMUNICATION,
        status=IntegrationStatus.COMING_SOON,
        auth_type=IntegrationAuthType.OAUTH2,
        description="Route agent replies to a Slack channel and receive notifications.",
        logo_slug="slack",
    ),
    IntegrationProvider(
        id="hubspot",
        name="HubSpot",
        category=IntegrationCategory.CRM,
        status=IntegrationStatus.LIVE,
        auth_type=IntegrationAuthType.OAUTH2,
        description="Sync leads, tickets, and companies with HubSpot CRM.",
        logo_slug="hubspot",
        scopes=["oauth", "tickets", "contacts"],
    ),
    IntegrationProvider(
        id="notion",
        name="Notion",
        category=IntegrationCategory.PRODUCTIVITY,
        status=IntegrationStatus.COMING_SOON,
        auth_type=IntegrationAuthType.OAUTH2,
        description="Let the project manager agent create pages and update docs.",
        logo_slug="notion",
    ),
    IntegrationProvider(
        id="atlassian",
        name="Atlassian",
        category=IntegrationCategory.PRODUCTIVITY,
        status=IntegrationStatus.LIVE,
        auth_type=IntegrationAuthType.OAUTH2,
        description="Sync Jira projects and tasks with your project manager agent.",
        logo_slug="atlassian",
        scopes=[
            "read:jira-work",
            "write:jira-work",
            "read:jira-user",
            "manage:jira-project",
            "offline_access",
        ],
        docs_url="https://developer.atlassian.com/cloud/jira/platform/oauth-2-3lo-apps/",
    ),
    IntegrationProvider(
        id="google_calendar",
        name="Google Calendar",
        category=IntegrationCategory.CALENDAR,
        status=IntegrationStatus.LIVE,
        auth_type=IntegrationAuthType.OAUTH2,
        description="Schedule posts and meetings against your Google Calendar.",
        logo_slug="google-calendar",
        scopes=["openid", "email", "https://www.googleapis.com/auth/calendar.events"],
    ),
]

_PROVIDER_BY_ID: dict[str, IntegrationProvider] = {p.id: p for p in _PROVIDERS}


def get_providers() -> list[IntegrationProvider]:
    """Return all known integration providers, ordered by registration."""
    return list(_PROVIDERS)


def get_provider(provider_id: str) -> IntegrationProvider | None:
    """Return a single provider by id, or None if unknown."""
    return _PROVIDER_BY_ID.get(provider_id)

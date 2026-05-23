---
title: Integrations
order: 1
tags: [integrations, hubspot, linkedin, google, qdrant]
summary: Architecture of external integrations, OAuth flows, and the integration registry.
audience: engineer
last_updated: "2026-05-23"
---

# Integrations

External service integrations are per-user OAuth connections managed by the platform. Each integration has a **credential** stored in the database and a **client** instantiated per request using that credential.

## Integration catalog

The auto-generated catalog at `/api/docs/section/auto/integrations` lists all registered integrations with their connection status key and scope.

| Integration | Provider | Auth type | Credential table |
|------------|---------|-----------|-----------------|
| HubSpot | CRM | OAuth 2.0 | `hubspot_credential` |
| LinkedIn | Social | OAuth 2.0 | (per-user in `user_account` via `linkedin_access_token`) |
| Google Calendar | Calendar | OAuth 2.0 | (per-user token fields) |
| Atlassian (Jira) | Project | OAuth 2.0 | (per-user token fields) |
| Groq | LLM | API key | Platform-level `.env` |
| Qdrant | Vector DB | API key | Platform-level `.env` |
| LangSmith | Observability | API key | Platform-level `.env` |

## OAuth flow pattern

All per-user OAuth integrations follow the same pattern:

```mermaid
sequenceDiagram
    participant User
    participant Frontend
    participant Backend
    participant Provider

    User->>Frontend: Click "Connect HubSpot"
    Frontend->>Backend: GET /api/hubspot/auth
    Backend->>Backend: Generate state token (store in Redis, TTL 10 min)
    Backend-->>Frontend: redirect_url (provider's consent screen)
    Frontend->>Provider: Redirect to consent screen
    Provider->>Backend: GET /api/hubspot/callback?code=...&state=...
    Backend->>Backend: Validate state token from Redis
    Backend->>Provider: Exchange code for access + refresh tokens
    Backend->>DB: INSERT/UPSERT hubspot_credential
    Backend-->>Frontend: Redirect to /studio/integrations?connected=hubspot
```

## Integration registry

`src/swarm/integrations/registry.py` maps integration names to metadata:

```python
INTEGRATION_REGISTRY = {
    "hubspot": IntegrationSpec(
        name="hubspot",
        display_name="HubSpot",
        description="CRM for tickets and leads",
        scopes=["oauth", "tickets", "contacts"],
        docs_url="https://developers.hubspot.com",
    ),
    ...
}
```

The auto-generator (`generators/integrations.py`) reads this registry to produce the catalog doc.

## Error handling

When a tool attempts to use an integration the user has not connected, it raises `HubspotNotConnectedError` (or equivalent). The tool catches this and returns a user-friendly message:

> "You haven't connected HubSpot yet. Go to Studio > Integrations to connect."

Route handlers return HTTP 409 with `{"error": "integration_required", ...}` when the credential is missing.

## Platform-level integrations

These are configured once in `.env` and apply to all users:

| Service | Env var prefix | Used for |
|---------|---------------|---------|
| Groq | `SWARM_GROQ_*` | LLM inference for all agents |
| Qdrant | `SWARM_QDRANT_*` | Knowledge base vector search |
| LangSmith | `SWARM_LANGSMITH_*` | Observability traces |
| Redis | `SWARM_REDIS_URL` | Session store, cache, pub/sub |
| PostgreSQL | `SWARM_DATABASE_URL` | Primary database |

See the auto-generated env vars reference at `/api/docs/section/auto/env-vars` for a full list.

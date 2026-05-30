---
title: System Architecture
order: 2
tags: [architecture, diagram, components]
summary: Component map, request lifecycle, and how every major service connects.
audience: engineer
last_updated: "2026-05-23"
---

# System Architecture

## Component map

```mermaid
graph TD
    subgraph Clients
        A[Web App / Next.js]
        B[Chatwoot]
        C[n8n workflows]
    end

    subgraph Backend["Backend (FastAPI)"]
        D[API Routes]
        E[ConversationService]
        F[LangGraph Supervisor Graph]
        G[ToolRegistry]
    end

    subgraph Agents
        H[Supervisor Node]
        I[Tech Support]
        J[Sales]
        K[Project Manager]
        L[Marketing]
    end

    subgraph Storage
        M[(PostgreSQL)]
        N[(Redis Stack)]
        O[(Qdrant)]
    end

    subgraph External
        P[Groq API]
        Q[HubSpot]
        R[LinkedIn API]
        S[LangSmith]
    end

    A -- "WebSocket /api/chat/ws/SESSION_ID" --> D
    B -- "POST /api/chatwoot/webhook" --> D
    C -- "POST /api/webhook/{slug}" --> D
    D --> E
    E --> F
    F --> H
    H --> I & J & K & L
    I & J & K & L --> G
    G --> M & Q & R
    E --> N
    I & J & K & L --> O
    F --> N
    D --> S
```

## Request lifecycle (WebSocket chat turn)

1. Client opens `WebSocket /api/chat/ws/{session_id}` with httpOnly session cookie
2. `_authenticate_ws_user` decodes JWT from cookie; validates session ownership
3. Message payload `{type:"message", content:"..."}` received
4. `ConversationService.stream_web_message()` called:
   - Load conversation history from Redis `messages:{session_id}`
   - Load `thread_id` for LangGraph checkpointer
   - Call `agent_graph.astream(state, config, stream_mode=["messages","updates"])`
5. LangGraph streams events; server emits typed WS frames: `ack → supervisor_decision → agent_started → token* → final → done`
6. History persisted to Redis; session title auto-derived on first message

## Source layout

```
src/swarm/
  agents/           LangGraph nodes, supervisor, specialist thin wrappers
  api/
    auth/           JWT dependencies, security helpers
    models/         Pydantic request/response models
    routes/         FastAPI routers (one file per domain)
    services/       Business logic (ConversationService, DocsService, AutomationService)
  database/
    models/         SQLModel table definitions
    repositories/   Data-access objects (HubSpot, Atlassian adapters)
  integrations/     Third-party clients (HubSpot, LinkedIn, Groq, LangSmith)
  prompts/          System prompt templates + context dataclasses
  tools/            SwarmBaseTool subclasses (ticket, CRM, project, marketing)
  workers/          arq async tasks (content generation, notifications, schedules)
webapp/
  src/
    app/            Next.js App Router pages (route groups: public, onboarding, app, admin, super)
    features/       Domain feature folders (auth, chat, docs, workspace, studio, ...)
    hooks/          Shared React hooks
    lib/            API client, JWT edge decoder, utils
```

## Service initialization order (lifespan)

All services are attached to `app.state.*` inside the FastAPI `@asynccontextmanager` lifespan.

| Order | Service | Key |
|-------|---------|-----|
| 1 | LangSmith init | — |
| 2 | RedisStore | `redis_store` |
| 3 | PostgreSQL engine | — (via `get_session` dependency) |
| 4 | QdrantService | `qdrant_service` |
| 5 | LLMService / GroqChatModel | `llm_service` / `supervisor_llm` |
| 6 | PromptManager | `prompt_manager` |
| 7 | ContextBuilder | `context_builder` |
| 8 | LinkedinClient | `linkedin_client` |
| 9 | ChatwootClient | `chatwoot_client` |
| 10 | HubSpot / Google / Atlassian clients | `*_client` |
| 11 | ToolRegistry | `tool_registry` |
| 12 | AgentGraph + Checkpointer | `agent_graph` |
| 13 | TurnRegistry | `turn_registry` |
| 14 | DocsService | `docs_service` |
| 15 | ConversationService | `conversation_service` |

---

## Architecture patterns

### System-level patterns

**Layered (N-Tier) Architecture**
The codebase enforces a strict dependency direction: Routes → Services → Agents/Repositories → Integrations → Storage. Nothing in a lower layer imports from a higher one. This makes each layer independently testable and replaceable.

```
Routes          (HTTP/WS boundary — no business logic)
  Services      (orchestration — ConversationService, AutomationService, DocsService)
    Agents      (LangGraph graph — AI reasoning)
    Repos       (data access — HubSpot, DB, Qdrant)
  Integrations  (third-party clients — Groq, LinkedIn, HubSpot SDK)
  Storage       (Postgres, Redis, Qdrant)
```

**Event-Driven (async, message-passing)**
Asynchronous work is decoupled from the HTTP cycle via two mechanisms:
- **arq job queue** — the API enqueues `content_generation` jobs on Redis; the worker process picks them up independently
- **Redis pub/sub** — when a draft is ready, the worker publishes to `notifications:{user_id}`; the notification bell polls or the server pushes
- **Webhook triggers** — `POST /api/webhook/{slug}` accepts external events (n8n, Zapier) and enqueues jobs without blocking

---

### Design patterns

| Pattern | Where it appears | What it does |
|---------|-----------------|-------------|
| **Factory** | `make_chat_model()`, `make_llm_service()`, `make_ticket_repository()`, `make_lead_repository()` | Centralises construction logic; callers receive a ready-to-use object without knowing which concrete class was created |
| **Strategy** | `BaseLLMService` → `GroqLLMService` / `NoOpLLMService`; `BaseChatModel` → `GroqChatModel` / `LocalQwenChatModel` / `OllamaModel` | Swaps inference backends at startup without changing agent code |
| **Repository** | `HubspotTicketRepository`, `HubspotLeadRepository` | Isolates data-access logic behind a consistent interface; tools call `.create_ticket()` regardless of whether the backend is HubSpot or a future DB table |
| **Template Method** | `SwarmBaseTool` base class | Defines the skeleton of tool execution (schema validation, error wrapping); subclasses override only `_run()` / `_arun()` |
| **Command** | LangGraph `Command(goto=...)` | Specialists return a `Command` object that encodes where to route next; the graph executor acts on it, not the specialist itself |
| **Observer** | Redis pub/sub notification channel | Workers publish events; the notification service subscribes and delivers without either side knowing the other exists |
| **Dependency Injection** | FastAPI `Depends(get_session)`, `Depends(require_admin)`, `app.state.*` | Services and auth guards are injected at the framework level, keeping route handlers thin and trivially mockable in tests |
| **Proxy** | Next.js middleware (`proxy.ts`), `api.ts` silent-refresh client | The middleware is an edge proxy that enforces auth before a request ever reaches a page; the API client proxies retry logic transparently to all callers |

---

### Is this a microservice?

**No — Swarm is a modular monolith, not a microservice architecture.**

| Dimension | Microservices | Swarm |
|-----------|--------------|-------|
| Deployable units | One per domain service | One FastAPI app + one arq worker |
| Database | One per service (schema isolation) | One shared PostgreSQL instance |
| Inter-service comms | HTTP/gRPC/message bus | In-process function calls |
| Team ownership boundary | Per-service team | Single codebase |
| Independent scaling | Per service | Scale the whole API horizontally |
| Network blast radius on failure | Partial | App-wide |

The arq worker is the only separately deployed process, and it shares the same codebase, database, and Redis instance as the API — so it is better described as a **background worker tier** within a monolith, not a separate service.

**What it does share with microservice thinking:**

- Domain isolation — each domain (`auth`, `chat`, `workspace`, `studio`) is a self-contained feature folder with its own routes, service, types, and tests. Extracting any one of them into a separate service later would be a bounded, predictable migration.
- Adapter pattern on external dependencies — HubSpot and LinkedIn are accessed through typed client wrappers; swapping them out touches only the integration layer.
- Async decoupling — the job queue and pub/sub channels decouple producers from consumers exactly as a message broker would in a microservice system.

The practical verdict: Swarm is architected in a way that makes it **microservice-ready** without carrying the operational overhead of microservices at this stage of the project.

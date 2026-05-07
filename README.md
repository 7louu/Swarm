<p align="center">
  <img src="webapp/public/swarm_logo.svg" alt="Swarm Logo" width="180" />
</p>
<h1 align="center">Swarm</h1>
<p align="center">Multi-Agent Conversational AI Platform</p>

---

## Overview

Swarm is a multi-agent conversational AI platform where specialized AI agents collaborate in real time to handle complex, multi-domain workflows. Instead of a single chatbot, conversations are orchestrated by a Supervisor that routes requests to the right specialist, manages handoffs between agents, and maintains a full collaboration trail visible to the user.

> Full documentation is coming soon. This README covers the essentials to understand and run the platform.

---

## Agents

The platform has one Supervisor and four specialist agents.

| Agent | What it does |
|-------|-------------|
| **Supervisor** | Reads every user message and decides which specialist should respond. Does not reply directly — only routes. Manages handoffs between agents with a maximum of 6 hops per turn. |
| **Tech Support** | Handles technical issues, errors, and infrastructure questions. Creates and tracks support tickets via HubSpot. Has access to a knowledge base of troubleshooting docs and error codes. |
| **Sales** | Handles pricing, demos, lead qualification, and commercial questions. Manages contacts and leads directly in HubSpot. Has access to product catalog and pricing knowledge. |
| **Project Manager** | Handles project tracking, task creation, sprint planning, and deadlines. Creates and updates projects and tasks directly in Atlassian Jira. |
| **Marketing** | Drafts content, schedules LinkedIn posts, and handles publishing. Produces content drafts that go through an approval workflow before being published. |

Each agent has its own system prompt, persona, knowledge base, and set of tools. Agents can hand off to each other mid-conversation when a request spans multiple domains.

---

## Technology Stack

| Layer | Technology | Notes |
|-------|------------|-------|
| Agent orchestration | LangGraph `StateGraph` | Supervisor + 4 specialist nodes, `Command(goto=...)` routing |
| LLM (primary) | Qwen3:4B via Transformers | GPU, INT4/INT8 quantization via BitsAndBytes |
| LLM (cloud fallback) | Groq (Llama 3.3-70B agents / 3.1-8B supervisor) | Selected via `SWARM_LOCAL_LLM_BACKEND=groq` |
| LLM (local fallback) | Ollama | Selected via `SWARM_LOCAL_LLM_BACKEND=ollama` |
| Fine-tuning | PEFT + TRL SFTTrainer | LoRA adapters, per-agent versioned |
| Vector search | Qdrant + fastembed | Dense embeddings, per-domain collections |
| Graph checkpointer | LangGraph Redis checkpointer | `thread_id=session_id`, 24h TTL, refresh-on-read |
| Backend API | FastAPI + Uvicorn | REST + WebSocket (`/api/chat/ws/{session_id}`) |
| Background workers | arq | Content generation, LinkedIn publishing, schedule checks, push notifications |
| Database | PostgreSQL 16 + SQLAlchemy + Alembic | Async with asyncpg |
| Session store | Redis Stack | Chat history, RAG cache, pub/sub, arq queue |
| Observability | LangSmith | Fail-closed (disabled unless `LANGSMITH_TRACING_V2=true` + API key set) |
| CRM | HubSpot OAuth | Tickets + Leads, per-user credentials |
| Project tracking | Atlassian Jira OAuth | Projects + Tasks, per-user credentials |
| Social | LinkedIn OAuth | Content publishing |
| Frontend | Next.js 15 + Tailwind + shadcn/ui | App Router, WebSocket streaming with provisional bubbles |
| Auth | JWT (HS256) + Google OAuth | httpOnly cookies, refresh token rotation |
| Testing | pytest + pytest-asyncio | GPU tests excluded via `-m "not gpu"` marker |
| Linting | Ruff | `ruff check` + `ruff format` on pre-commit |

---

## Integrations

| Integration | Protocol | Scope |
|-------------|----------|-------|
| HubSpot | OAuth 2.0 per-user | Contacts (leads), Tickets — HubSpot is source of truth |
| Atlassian Jira | OAuth 2.0 (3LO) per-user | Projects, Tasks — Jira is source of truth |
| LinkedIn | OAuth 2.0 per-user | Content publishing (agent tool + automation pipeline) |
| Google | OpenID Connect | Login / account creation |
| Chatwoot | Webhook inbound | External conversation ingestion |

---

## Infrastructure

All services are defined in `docker-compose.yml`:

```
postgres:16          — primary database (healthcheck: pg_isready)
redis-stack-server   — Redis with modules for pub/sub and search
qdrant/qdrant        — vector database (healthcheck: /readyz)
```

The FastAPI backend and arq workers run outside Docker during development and connect to the containerized services.

---

## Getting Started

```bash
# 1. Clone and set up environment
git clone <repo>
cp .env.example .env
# Fill in .env (database, Redis, Groq API key minimum)

# 2. Start infrastructure
swarm docker up postgres redis qdrant -d

# 3. Install backend dependencies and apply migrations
python -m venv .venv
source .venv/bin/activate   # or .\.venv\Scripts\Activate.ps1 on Windows
pip install -e .
alembic upgrade head

# 4. Start the API
swarm dev --reload

# 5. Start background workers (separate terminal)
swarm worker

# 6. Start the frontend (separate terminal)
swarm webapp
```

---

## CLI

The `swarm` command is installed with the package (`pip install -e .`) and wraps all common dev tasks.

| Command | Description |
|---------|-------------|
| `swarm dev [--port N] [--reload]` | Start the FastAPI server via Uvicorn |
| `swarm worker` | Start the arq background worker |
| `swarm webapp [--port N]` | Start the Next.js dev server |
| `swarm db migrate` | Apply pending Alembic migrations |
| `swarm db revision <msg>` | Auto-generate a new migration |
| `swarm db downgrade [--revision X]` | Roll back one step (or to a target revision) |
| `swarm db status` | Show current migration revision |
| `swarm db create-super-admin` | Bootstrap the first super admin (interactive) |
| `swarm docker up [services...]` | Start Docker Compose services (detached by default) |
| `swarm docker down [-v]` | Stop services, optionally remove volumes |
| `swarm rag ingest [--domain X]` | Ingest knowledge docs into Qdrant (all domains or one) |
| `swarm finetune --dataset <path> --adapter-version <tag>` | Run a LoRA fine-tuning job |
| `swarm lint [--fix]` | Run Ruff linter/formatter on `src/` |
| `swarm test [pytest args...]` | Run the test suite (extra args forwarded to pytest) |

---

## Code Quality and CI

### Lefthook (pre-commit)

Lefthook runs automatically on every `git commit`. Checks run in parallel:

- **ruff-check** — lints and auto-fixes all staged `.py` files
- **ruff-format** — formats all staged `.py` files and re-stages them
- **eslint** — lints all staged `webapp/**/*.{ts,tsx}` files
- **conventional-commit** — validates the commit message format against Conventional Commits

### GitLab CI

The pipeline runs on all merge requests and on every push to `main`. It has two sequential stages:

**lint** —
- Installs `ruff`, runs `ruff check src/ tests/` and `ruff format --check src/ tests/`
- Fails fast if any file is non-compliant

**test** —
- Installs the package via `pip install -e .`
- Runs `pytest -m "not gpu" tests/` (GPU tests are excluded — they require local CUDA hardware)

---
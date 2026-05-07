<div align="center">
  <img src="webapp/public/swarm_logo.svg" alt="Swarm Logo" width="180" />
  <h1>Swarm</h1>
  <p>Multi-Agent Conversational AI Platform</p>
</div>

---

## Overview

Swarm is a production-grade multi-agent conversational AI platform built on top of **LangGraph** and a **Mixture-of-Experts (MoE)** routing architecture. The platform replaces the traditional single-chatbot model with an autonomous ecosystem of specialized AI agents that collaborate in real time to handle complex, multi-domain customer workflows.

A **Supervisor agent** orchestrates every conversation. It reads the user's intent, selects the most appropriate specialist, and manages structured handoffs between agents across a bounded hop budget. Specialists execute tasks autonomously using tool bindings (CRM writes, Jira updates, LinkedIn publishing, knowledge retrieval) and signal back to the supervisor via `finish_turn` or `request_handoff` calls. The full agent trail is persisted and surfaced in the UI.

---

## Agents

### Supervisor
The central orchestration layer built as a LangGraph `StateGraph` node. It does not converse with users — it decides. On every turn it receives a structured context (user message, conversation summary, agent trail, last specialist reply, pending handoff signal, hop count) and responds with a single JSON routing decision. Maximum 6 hops per turn (`MAX_HOPS=6`). Uses the Groq supervisor model (`llama-3.1-8b-instant` by default, configurable via `SWARM_GROQ_SUPERVISOR_MODEL`).

### Tech Support
Handles technical issues, crash reports, deployment problems, and infrastructure questions. Creates and tracks support tickets via HubSpot. Knowledge base covers error code tables, troubleshooting flows, and internal runbooks.

### Sales
Handles pricing inquiries, lead qualification, demos, and commercial questions. Manages leads as HubSpot Contacts (lifecycle stage, lead status, source). Tools: `CreateLeadTool`, `UpdateLeadTool`, `QualifyLeadTool`. Knowledge base covers product catalog, pricing logic, and objection handling scripts.

### Project Manager
Handles project tracking, task creation and updates, sprint planning, and deadlines. Source of truth is Atlassian Jira via per-user OAuth. Tools: `CreateProjectTool`, `ListProjectsTool`, `CreateTaskTool`, `UpdateTaskTool`, `ListTasksTool`. Knowledge base covers project workflows, team structures, and task templates.

### Marketing
Handles content creation, LinkedIn post drafting, scheduling, and publishing. Generates `ContentDraft` artifacts (status: `pending -> approved -> posted`). Tools: `CreateDraftTool`, `UpdateDraftTool`, `ApproveDraftTool`, `PublishDraftTool`. Publishing hits LinkedIn's API directly via the user's OAuth token. An automation pipeline (triggers + schedules) runs content generation as background arq jobs with in-app notifications.

---

## Local LLM

The platform is built to run entirely on local GPU hardware using **Qwen3:4B** loaded via Hugging Face Transformers. This was a core design goal: no dependency on external inference APIs in the primary execution path.

**Model loading.** `LLMService` loads the model from the Hugging Face hub using `AutoModelForCausalLM.from_pretrained` with `device_map="cuda:0"` and `dtype=torch.float16`. VRAM allocation and cache are logged at startup.

**Quantization.** Three quantization profiles are supported via `BitsAndBytesConfig`:
- `INT4` — 4-bit quantization
- `INT8` — 8-bit quantization
- `none` — full precision

**Chat model integration.** `LocalQwenChatModel` wraps `LLMService` as a LangChain `BaseChatModel`. It handles message parsing (system / human / AI / tool messages), applies the Qwen chat template via `tokenizer.apply_chat_template`, and supports tool definitions injected at generation time. The same class integrates seamlessly into the LangGraph `StateGraph` nodes via `bind_tools`.

---

## Fine-Tuning

Each specialist agent supports per-agent LoRA fine-tuning using the **PEFT + TRL (SFTTrainer)** stack. Fine-tuned adapters are loaded at inference time on top of the base Qwen model.

**Training pipeline.** `Trainer` in `src/swarm/finetuning/trainer.py` orchestrates the full flow:
1. Load and quantize the base model via `LLMService`
2. Prepare for k-bit training with `prepare_model_for_kbit_training`
3. Wrap with `LoraConfig` (default: `r=8`, `lora_alpha=16`, `lora_dropout=0.05`, target modules `q_proj`, `v_proj`, `k_proj`, `o_proj`)
4. Train with `SFTTrainer` using `TrainingArguments` (gradient checkpointing enabled, `gradient_accumulation_steps=8`)
5. Save the adapter and `finetuning_config.json` to a versioned output directory

**Dataset format.** `DatasetHandler` loads `.jsonl` files (separate `train.jsonl` and `test.jsonl`). Each record is a multi-turn conversation in the Qwen chat template format, including tool call demonstrations.

**Adapter management.** `AdapterManager` handles the full adapter lifecycle: `list_available_adapters`, `load_adapter` (via `PeftModel.from_pretrained`), `unload_adapter`, and `hot_swap_adapter` (switch between loaded adapters at runtime without reloading the base model). Each specialist can carry its own named adapter version, passed as `adapter_name` through the agent node to `LocalQwenChatModel`.

---

## Context, System Prompts, and Knowledge

### System Prompts
Each agent has a dedicated system prompt template in `src/swarm/prompts/system/` (`.txt` files). Templates use Python `str.format` substitution — `ContextBuilder.get_system_prompt` fills in per-turn context variables (agent name, company profile, persona, tone directives, RAG results, user preferences, and conversation history). Templates are loaded once and cached in memory.

### Agent Profiles and Tone
Default personas, company descriptions, and tone directives live in `src/swarm/prompts/agent_defaults.yaml`. The `ContextBuilder` loads this file at startup and applies tone presets (`professional`, `casual`, `empathetic`, etc.) as expanded prose directives rather than raw labels.

### User Preference Layer
Users can configure per-agent tone presets and free-form custom instructions (`UserAgentPreference` model, stored in PostgreSQL). These are resolved at context build time and appended to the system prompt, giving each user a personalized agent behavior without modifying shared templates.

### Knowledge Base and RAG+CAG Hybrid

Each specialist domain has a dedicated knowledge directory under `src/swarm/knowledge/` containing Markdown documents organized into sections.

**Ingestion.** `DocumentIngester` chunks each document by `##` headings, assigns stable integer IDs (SHA-256 of `domain:filename:chunk_index`), and upserts into Qdrant using `fastembed` for dense embeddings. A SHA-256 checksum of all filenames + file bytes is stored in Redis; unchanged domains are skipped on restart (incremental ingestion).

**Retrieval (RAG).** On every agent turn, `_retrieve_knowledge` runs a top-5 semantic search against the agent's Qdrant collection keyed on the last user message. Results are injected into the system prompt as a `[Knowledge]` block before the LLM call.

**Cache layer (CAG).** The retrieval result is cached in Redis under a key derived from `sha256[:16]` of the last user message, with a 1-hour TTL (`rag_cache_ttl=3600`). Repeated questions with the same semantic fingerprint skip the Qdrant round-trip entirely and read from the Redis L1 cache. This hybrid approach (CAG for hot queries, RAG for novel ones) keeps per-turn latency low without sacrificing knowledge freshness.

**In-turn follow-up.** `KnowledgeSearchTool` remains available to agents for mid-turn explicit lookups beyond the pre-fetched context block.

---

## Authentication

Authentication is stateless and cookie-based. No sessions are stored server-side outside of the JWT payload itself.

**JWT tokens.** The platform issues two tokens on login:
- **Access token** — short-lived (default 15 minutes), signed with HS256. Stored in an `httpOnly` cookie scoped to `/`.
- **Refresh token** — long-lived (default 14 days). Stored in a separate `httpOnly` cookie scoped to `/api/auth` only, preventing it from being sent on regular API calls.

**Cookie security.** Both cookies are `httpOnly` (not accessible to JavaScript), `secure` (HTTPS only in production), and `SameSite` configurable (`lax` / `strict` / `none`). Domain and SameSite settings are fully configurable via environment variables. The short scope on the refresh cookie (`/api/auth`) means it is only transmitted to token-renewal endpoints, minimizing exposure.

**Token refresh flow.** When the access token expires, the frontend transparently calls `POST /api/auth/refresh` with the refresh cookie. The backend validates the refresh token, checks the `RefreshToken` record in PostgreSQL (rotation + revocation support), issues a new access token, and rotates the refresh token. The user session continues uninterrupted.

**Google OAuth.** Users can authenticate via Google OpenID Connect. The OAuth flow uses a short-lived signed state token (JWT, 10-minute TTL) stored in a temporary cookie to prevent CSRF. On callback, the backend exchanges the code for an id_token, verifies it against Google's userinfo endpoint, and upserts the user record.

**Roles.** Two roles exist: `user` and `admin`. A `super_admin` flag on the `User` model gates superadmin-only routes (role management, audit log). Role and super status are embedded in the JWT payload.

**Email verification.** Optional (controlled by `SWARM_AUTH_REQUIRE_EMAIL_VERIFICATION`). Verification tokens are stored in PostgreSQL and expire after use.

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

The `swarm` command is installed via `pip install -e .` and provides a set of subcommands for common development tasks, built with **Typer**.

```
swarm --help
```

### `swarm dev`
Start the FastAPI development server via Uvicorn.

```bash
swarm dev
swarm dev --port 9000 --reload   # custom port + auto-reload
```

Options: `--host`, `--port`, `--reload`

---

### `swarm worker`
Start the arq background worker (content generation, LinkedIn publishing, schedule checks, push notifications).

```bash
swarm worker
```

---

### `swarm webapp`
Start the Next.js frontend dev server from the `webapp/` directory.

```bash
swarm webapp
```

---

### `swarm db`
Alembic database migration commands.

| Command | Description |
|---------|-------------|
| `swarm db migrate` | Apply all pending migrations (`alembic upgrade head`) |
| `swarm db revision <message>` | Auto-generate a new migration revision |
| `swarm db downgrade` | Roll back one step (or to a specific revision via `--revision`) |
| `swarm db status` | Show current migration revision (`alembic current`) |
| `swarm db create-super-admin` | Bootstrap the first super admin account (interactive prompts for email + password) |

---

### `swarm docker`
Docker Compose shortcuts.

| Command | Description |
|---------|-------------|
| `swarm docker up [services...]` | Start services detached (default: all). Pass service names to start a subset. `--no-detach` to run in foreground |
| `swarm docker down` | Stop all services. `--volumes` / `-v` to also remove named volumes |

---

### `swarm rag`
RAG / vector store management.

| Command | Description |
|---------|-------------|
| `swarm rag ingest` | Ingest all knowledge domains into Qdrant |
| `swarm rag ingest --domain sales` | Ingest a single domain |

Ingestion chunks documents by `##` headings, computes per-domain SHA-256 checksums, and skips unchanged domains.

---

### `swarm finetune`
Run a LoRA fine-tuning job against a dataset directory.

```bash
swarm finetune \
  --dataset src/swarm/finetuning/datasets/sales \
  --adapter-version v4 \
  --epochs 4 \
  --lr 2e-4 \
  --batch-size 1
```

Options: `--dataset` (required), `--adapter-version` (required), `--epochs`, `--lr`, `--batch-size`

---

### `swarm lint`
Run Ruff linter and formatter on `src/`.

```bash
swarm lint
swarm lint --fix
```

---

### `swarm test`
Run the test suite via pytest. All extra arguments are forwarded directly to pytest.

```bash
swarm test
swarm test -m "not gpu"
swarm test tests/test_supervisor.py
```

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

## Environment Variables

### Database
| Variable | Description |
|----------|-------------|
| `SWARM_DATABASE_URL` | SQLAlchemy async DSN |
| `SWARM_POSTGRES_USER` / `_PASSWORD` / `_DB` | Docker Compose credentials |
| `SWARM_DB_ENCRYPTION_KEY` | AES key for encrypted credential columns |

### Redis
| Variable | Description |
|----------|-------------|
| `SWARM_REDIS_HOST` / `_PORT` / `_PASSWORD` | Redis connection |

### LLM
| Variable | Description |
|----------|-------------|
| `SWARM_LOCAL_LLM_BACKEND` | `transformers` |

### Auth
| Variable | Description |
|----------|-------------|
| `SWARM_JWT_SECRET_KEY` | Min 32 chars, used for HS256 signing |
| `SWARM_JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Default 15 |
| `SWARM_JWT_REFRESH_TOKEN_EXPIRE_DAYS` | Default 14 |
| `SWARM_AUTH_COOKIE_SECURE` | `true` in production |
| `SWARM_AUTH_COOKIE_SAMESITE` | `lax` / `strict` / `none` |
| `SWARM_AUTH_REQUIRE_EMAIL_VERIFICATION` | `true` / `false` |
| `SWARM_GOOGLE_CLIENT_ID` / `_SECRET` / `_REDIRECT_URI` | Google OAuth |

### Integrations
| Variable | Description |
|----------|-------------|
| `SWARM_HUBSPOT_CLIENT_ID` / `_SECRET` / `_REDIRECT_URI` | HubSpot OAuth |
| `SWARM_ATLASSIAN_CLIENT_ID` / `_SECRET` / `_REDIRECT_URI` | Jira OAuth |
| `SWARM_LINKEDIN_CLIENT_ID` / `_SECRET` / `_REDIRECT_URI` | LinkedIn OAuth |

### Observability
| Variable | Description |
|----------|-------------|
| `LANGSMITH_TRACING_V2` | `true` to enable tracing (fail-closed by default) |
| `LANGSMITH_API_KEY` | Required when tracing is enabled |
| `LANGSMITH_PROJECT` | Project name in LangSmith (default `Swarm`) |
---
title: Development Guide
order: 1
tags: [development, setup, local, commands]
summary: How to set up the project locally, run tests, and use the development tools.
audience: engineer
last_updated: "2026-05-23"
---

# Development Guide

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Python | 3.11+ | Backend runtime |
| Node.js | 20+ | Frontend tooling |
| pnpm | 9+ | Frontend package manager |
| Docker Desktop | Latest | PostgreSQL + Redis Stack |
| Git | Latest | Version control |

## Initial setup

```powershell
# 1. Clone and enter the repo
git clone <repo_url>
cd swarm

# 2. Create and activate a Python virtual environment
python -m venv .venv
& .\.venv\Scripts\Activate.ps1

# 3. Install Python dependencies (dev + prod)
pip install -e ".[dev]"

# 4. Copy the example env and fill in secrets
cp .env.example .env
# Edit .env — see auto/env-vars for every variable

# 5. Start infrastructure (Postgres + Redis Stack)
docker compose up -d

# 6. Run database migrations
alembic upgrade head

# 7. Install frontend dependencies
cd webapp
pnpm install
cd ..
```

## Running the backend

```powershell
& .\.venv\Scripts\Activate.ps1
uvicorn swarm.api.routes.main:app --reload --port 8000
```

FastAPI interactive docs: `http://localhost:8000/api/docs`

## Running the frontend

```powershell
cd webapp
pnpm dev
```

Next.js dev server: `http://localhost:3000`

The frontend proxies all `/api/*` requests to `http://localhost:8000` via `next.config.ts` rewrites.

## Running workers

The arq worker handles background tasks (content generation, schedule checks, notifications):

```powershell
& .\.venv\Scripts\Activate.ps1
python -m arq swarm.workers.settings.WorkerSettings
```

## Testing

### Backend

```powershell
& .\.venv\Scripts\Activate.ps1
pytest tests/ -m "not gpu"
```

Key markers:
- `-m "not gpu"` — skips tests that require a local GPU (do not remove this flag)
- `-k "test_auth"` — run only tests matching a pattern
- `-v` — verbose output
- `--tb=short` — shorter tracebacks

Test files follow `tests/test_{domain}.py` naming. Integration tests for docs routes are in `tests/integration/test_docs_routes.py`.

### Frontend

```powershell
cd webapp
pnpm lint          # ESLint
pnpm exec tsc --noEmit   # TypeScript type check
pnpm build         # Full production build (catches all issues)
```

## Commit conventions

Conventional commits are enforced via `lefthook` + `scripts/check_commit_msg.py`:

```
feat(auth): add google oauth callback
fix(agents): handle supervisor parse failure gracefully
docs(readme): add local setup instructions
test(chat): add websocket auth rejection case
```

Format: `type(scope)?: subject`
Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `ci`, `perf`, `build`, `revert`

## Environment variables

See the auto-generated reference at `/api/docs/section/auto/env-vars` for a full table grouped by domain. Never commit `.env` — only `.env.example` is tracked.

## Alembic migrations

```powershell
# After editing a SQLModel class
alembic revision --autogenerate -m "add_column_to_table"

# Review the generated file, then apply
alembic upgrade head

# Roll back
alembic downgrade -1

# Show current revision
alembic current
```

## Useful dev commands

| Command | Purpose |
|---------|---------|
| `docker compose logs -f postgres` | Stream Postgres logs |
| `docker compose logs -f redis` | Stream Redis logs |
| `alembic history` | Show migration history |
| `pnpm -C webapp lint --fix` | Auto-fix lint errors |

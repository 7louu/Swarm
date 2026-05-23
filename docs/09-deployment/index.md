---
title: Deployment
order: 1
tags: [deployment, docker, production, environment]
summary: Docker Compose setup, production environment variables, and health checks.
audience: engineer
last_updated: "2026-05-23"
---

# Deployment

## Local / development

The `docker-compose.yml` at the repo root starts the required infrastructure:

```powershell
docker compose up -d
```

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| `postgres` | `postgres:16` | 5432 | Primary database |
| `redis` | `redis/redis-stack-server:latest` | 6379 | Session store, cache, pub/sub, LangGraph checkpointer |

The `redis-stack-server` image is required (not plain `redis`) because:
- RediSearch module for full-text KB index
- RedisJSON module for structured data
- LangGraph checkpointer uses Redis Streams internally

The backend and frontend run outside Docker in development (`uvicorn` + `pnpm dev`).

## Production Docker build

### Backend

The backend ships as a standard Python container. A minimal `Dockerfile`:

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml .
RUN pip install --no-cache-dir .
COPY src/ ./src/
COPY alembic/ ./alembic/
COPY alembic.ini .
CMD ["uvicorn", "swarm.api.routes.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Frontend

```powershell
cd webapp
pnpm build          # Produces .next/
```

The `webapp/Dockerfile` builds the Next.js app for production.

## Worker process

The arq worker must run as a separate process alongside the API server:

```sh
python -m arq swarm.workers.settings.WorkerSettings
```

In production, this is a separate container or process manager entry.

## Required environment variables

See the full auto-generated table at `/api/docs/section/auto/env-vars`. Minimum required for production:

| Variable | Description |
|----------|-------------|
| `SWARM_DATABASE_URL` | PostgreSQL connection string (`postgresql+asyncpg://...`) |
| `SWARM_REDIS_URL` | Redis connection URL (`redis://...`) |
| `SWARM_JWT_SECRET` | Random 64-char secret for JWT signing |
| `SWARM_JWT_REFRESH_SECRET` | Separate secret for refresh tokens |
| `SWARM_DB_SECRET` | AES-256 secret for encrypted columns |
| `SWARM_GROQ_API_KEY` | Groq API key for LLM inference |
| `SWARM_QDRANT_URL` | Qdrant host URL |
| `SWARM_QDRANT_API_KEY` | Qdrant API key (if not localhost) |

## Database migration on deploy

Always run migrations before starting the new server version:

```sh
alembic upgrade head
```

In a container context, this is typically a pre-start script or a separate `migrate` container/job.

## Health check

`GET /api/health` returns:

```json
{
  "status": "ok",
  "db": "ok",
  "redis": "ok",
  "qdrant": "ok | degraded"
}
```

Qdrant degradation is non-fatal (the platform runs without vector search; agents fall back to Redis full-text).

## CORS

Set `SWARM_ALLOWED_ORIGINS` to a comma-separated list of allowed frontend origins:

```
SWARM_ALLOWED_ORIGINS=https://app.yourcompany.com
```

## Session TTL

`SWARM_SESSION_TTL` (default 86400 = 24 hours) controls the Redis TTL for chat session data. The TTL slides on every access.

## Feature flags

Flags are seeded by the initial migration. To enable/disable an agent platform-wide, toggle it in the super-admin UI at `/super/flags` or via:

```sql
UPDATE feature_flag SET enabled = false WHERE name = 'agent_marketing';
```

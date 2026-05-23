---
title: Database
order: 1
tags: [database, postgres, sqlmodel, alembic, migrations]
summary: Schema overview, SQLModel patterns, migration workflow, and naming conventions.
audience: engineer
last_updated: "2026-05-23"
---

# Database

PostgreSQL is the primary datastore. The ORM layer uses **SQLModel** (Pydantic + SQLAlchemy) with async sessions via `asyncpg`.

## Schema overview

| Table | Key columns | Notes |
|-------|-------------|-------|
| `user_account` | id, email, display_name, role, hashed_password, google_linked, onboarding_completed, deleted_at | Soft delete via `deleted_at` |
| `company_event` | id, user_id, event_type, status, payload JSONB | Audit + content generation trigger |
| `content_draft` | id, user_id, content, status, approved_at | Marketing output |
| `project` | id, user_id, name, description | PM agent output |
| `task` | id, project_id, user_id, title, status | Belongs to project |
| `hubspot_credential` | id, user_id, hub_id, access_token (encrypted), refresh_token (encrypted) | Per-user HubSpot OAuth |
| `user_schedule` | id, user_id, frequency, hour, day_of_week, payload JSONB, next_run_at | Automation |
| `notification` | id, user_id, type, payload JSONB, read_at | In-app notifications |
| `feature_flag` | id, name, enabled | Platform-wide feature gates |
| `message_log` | id, session_id, role, content, agent | Chat message archive |
| `tool_call_log` | id, session_id, tool_name, input, output, duration_ms | Tool invocation archive |
| `audit_log` | id, actor_id, action, entity, entity_id, diff JSONB | Admin action audit trail |
| `user_agent_preference` | user_id, agent_name, enabled | (Reserved — future per-user agent tuning) |
| `user_skill` | user_id, skill_name, data JSONB | (Reserved — future per-user KB) |

The auto-generated schema reference at `/api/docs/section/auto/models` shows all columns and types from live `SQLModel.metadata`.

## SQLModel patterns

### Defining a model
```python
class MyRecord(SQLModel, table=True):
    __tablename__ = "my_record"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="user_account.id", index=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
```

### Async session dependency
```python
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        yield session
```
Injected into route handlers via `Depends(get_session)`.

### Encrypted columns
Sensitive OAuth tokens use `sqlalchemy_utils.types.encrypted.auto.AutoEncryptedType` with AES-256 and a secret from `SWARM_DB_SECRET`. The column type is `StringEncryptedType`.

## Migrations (Alembic)

Migrations live in `alembic/versions/`. Always use autogenerate and then review:

```powershell
# Generate
alembic revision --autogenerate -m "describe_your_change"

# Review the generated file, then apply
alembic upgrade head

# Roll back one step
alembic downgrade -1
```

### Naming conventions

| Object | Convention |
|--------|-----------|
| Migration filename | `{hash}_{snake_case_description}.py` |
| Table name | `snake_case` (singular) |
| Column index | `ix_{table}_{column}` |
| Unique constraint | `uq_{table}_{columns}` |
| Check constraint | `ck_{table}_{description}` |

### Enum columns

All Python `enum.Enum` subclasses used in SQLModel columns **must** have a corresponding `USING` clause in the migration when adding to an existing table, because PostgreSQL requires explicit casting.

## Connection pool

Configured in `main.py` lifespan:

| Setting | Value | Notes |
|---------|-------|-------|
| `pool_size` | 10 | Concurrent connections |
| `max_overflow` | 20 | Burst capacity |
| `pool_timeout` | 30 s | Wait for available connection |
| `pool_pre_ping` | True | Validates connections before use |

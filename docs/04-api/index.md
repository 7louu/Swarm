---
title: API Conventions
order: 1
tags: [api, rest, conventions, fastapi]
summary: URL patterns, auth requirements, pagination, error format, and versioning.
audience: engineer
last_updated: "2026-05-23"
---

# API Conventions

The FastAPI backend exposes all endpoints under the `/api` prefix. An auto-generated interactive reference is available at `/api/docs` (Swagger UI) and `/api/redoc`.

## URL patterns

| Pattern | Example | Notes |
|---------|---------|-------|
| Resource list | `GET /api/tickets` | Paginated |
| Resource detail | `GET /api/tickets/{id}` | |
| Create resource | `POST /api/tickets` | Returns 201 + created object |
| Update resource | `PATCH /api/tickets/{id}` | Partial update, returns 200 |
| Delete resource | `DELETE /api/tickets/{id}` | Returns 204 |
| Action on resource | `POST /api/notifications/read-all` | Verb suffix on collection |

## Authentication

Every endpoint except `POST /api/auth/login`, `POST /api/auth/register`, `GET /api/auth/me` (tolerant), and `POST /api/webhook/{slug}` requires the `swarm_session` httpOnly cookie. Responses on auth failure:

| Code | Meaning |
|------|---------|
| 401 | Missing or expired token |
| 403 | Token valid but insufficient role |

## Pagination

Two patterns are used depending on whether the data source supports cursors:

### Offset / page-based (Postgres resources)
```json
{
  "items": [...],
  "total": 100,
  "page": 1,
  "page_size": 20
}
```
Query params: `?page=1&page_size=20`

### Cursor-based (HubSpot-backed resources)
```json
{
  "items": [...],
  "next_cursor": "opaque_string_or_null",
  "has_more": true
}
```
Query params: `?limit=20&after=opaque_cursor`
`next_cursor` is `null` when no more pages exist.

## Error format

All errors follow FastAPI's default validation error format for 422, and a custom format for domain errors:

```json
{
  "detail": "Human-readable message"
}
```

For integration errors (e.g. HubSpot not connected):
```json
{
  "error": "integration_required",
  "provider": "hubspot",
  "message": "Connect HubSpot to access this resource."
}
```
HTTP 409 is used for integration-required responses.

## Request bodies

All write endpoints accept `application/json`. File uploads (not yet implemented) would use `multipart/form-data`.

## Router organization

Each domain has its own router file in `src/swarm/api/routes/`. Routers are registered in `main.py` at the bottom with:

```python
app.include_router(router, prefix="/api", tags=["Domain"])
```

The auto-generated route table at `/api/docs/section/auto/routes` lists every endpoint with its method, path, and tags.

## Rate limiting

Applied selectively via Redis sliding window:

| Endpoint | Limit |
|----------|-------|
| `POST /api/auth/login` | 5 / 60 s per IP |
| `POST /api/webhook/{slug}` | 10 / 60 s per IP |

## CORS

Configured for local development: `localhost:3000` (Next.js) and `localhost:5173` (Vite, legacy). In production, configure `SWARM_ALLOWED_ORIGINS` to restrict.

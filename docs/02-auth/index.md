---
title: Authentication
order: 1
tags: [auth, jwt, security, cookies]
summary: httpOnly cookie JWT flow, token refresh, and how auth dependencies work in FastAPI.
audience: engineer
last_updated: "2026-05-23"
---

# Authentication

Swarm uses **JWT tokens stored in httpOnly cookies** — not `Authorization: Bearer` headers — to prevent XSS token theft. Two cookies are issued at login:

| Cookie | Name | TTL | Purpose |
|--------|------|-----|---------|
| Access token | `swarm_session` | 30 min | Proves identity on every request |
| Refresh token | `swarm_refresh` | 7 days | Used to silently reissue expired access tokens |

## Login flow

```mermaid
sequenceDiagram
    participant Browser
    participant FastAPI
    participant DB

    Browser->>FastAPI: POST /api/auth/login {email, password}
    FastAPI->>DB: SELECT user WHERE email=?
    DB-->>FastAPI: user row
    FastAPI->>FastAPI: bcrypt.checkpw(password, hash)
    FastAPI-->>Browser: Set-Cookie: swarm_session=<JWT>; HttpOnly; SameSite=Lax
    FastAPI-->>Browser: Set-Cookie: swarm_refresh=<refresh_JWT>; HttpOnly
```

## Silent refresh flow

When the access token expires (HTTP 401), the frontend API client (`lib/api.ts`) automatically:

1. Calls `POST /api/auth/refresh` with the refresh cookie
2. Server validates the refresh JWT, issues a new access JWT
3. Retries the original request once

Only one in-flight refresh runs at a time (`inflightRefresh` promise in `api.ts`).

## FastAPI dependencies

```python
# Any authenticated user
get_current_user: User = Depends(get_current_user)

# Admin or super_admin only
require_admin: User = Depends(require_admin)

# Super_admin only
require_super_admin: User = Depends(require_super_admin)
```

Each dependency decodes the JWT, does a **DB lookup** to verify the user is still active, and raises 401/403 as appropriate. The DB lookup is intentional: it catches deactivated users who still hold valid tokens.

## WebSocket auth

WebSocket connections cannot use standard dependency injection for cookies.
`_authenticate_ws_user(websocket)` reads `request.cookies[auth.cookie_name]` directly and calls `decode_access_token()`, then loads the User from DB.

## Rate limiting

Login endpoint applies a **sliding-window rate limit** (5 requests / 60 seconds per client IP) using Redis. Returns `429 Too Many Requests` + `Retry-After` header. Degrades gracefully if Redis is unavailable.

## Google OAuth

Google OAuth is available at `/auth/callback`. The flow:

1. Frontend redirects to Google consent screen
2. Google redirects to `/api/auth/google/callback?code=...`
3. Backend exchanges code for tokens, fetches user profile
4. Merges by email with existing accounts (`auth_provider` enum, `google_linked` bool)
5. Issues standard access + refresh cookies

## Key files

| File | Purpose |
|------|---------|
| `src/swarm/api/auth/security.py` | `hash_password`, `verify_password`, `create_access_token`, `decode_access_token` |
| `src/swarm/api/auth/dependencies.py` | `get_current_user`, `require_admin`, `require_super_admin` |
| `src/swarm/api/routes/auth.py` | Login, register, me, refresh, logout, Google OAuth |
| `src/swarm/database/models/user.py` | User model (`user_account` table) |
| `webapp/src/lib/api.ts` | Silent refresh client |
| `webapp/src/proxy.ts` | Middleware edge auth gate |

---
title: Roles and Permissions
order: 2
tags: [auth, roles, rbac, permissions]
summary: Three-tier role hierarchy — user, admin, super_admin — and what each can do.
audience: engineer
last_updated: "2026-05-23"
---

# Roles and Permissions

Swarm has three roles stored on the `user_account.role` column as a Postgres enum:

```
user < admin < super_admin
```

## Role capabilities

| Capability | user | admin | super_admin |
|-----------|------|-------|------------|
| Chat with agents | Yes | Yes | Yes |
| Manage own sessions | Yes | Yes | Yes |
| View workspace artifacts (own) | Yes | Yes | Yes |
| Access `/workspace` | Yes | Yes | Yes |
| Access `/studio` | Yes | Yes | Yes |
| View all users list | No | Yes | Yes |
| Deactivate / delete users | No | Yes | Yes |
| Resend verification emails | No | Yes | Yes |
| View analytics dashboard | No | Yes | Yes |
| Toggle feature flags | No | No | Yes |
| View audit log | No | No | Yes |
| Manage super-admins | No | No | Yes |
| Access `/super/*` routes | No | No | Yes |
| Access `/api/docs/*` | No | No | Yes |

## Guard details

### `require_admin`
```python
if current_user.role not in ("admin", "super_admin"):
    raise HTTPException(status_code=403)
```

### `require_super_admin`
```python
if current_user.role != "super_admin":
    raise HTTPException(status_code=403)
```

## Protected frontend routes

The Next.js middleware at `webapp/src/proxy.ts` reads the JWT on the **edge** (no DB call). It checks:

1. **Super prefixes** (`/super`, `/docs`, `/flags`, `/roles`) — requires `role=super_admin`
2. **Admin prefixes** (`/users`, `/admin`) — requires `role=admin|super_admin`
3. **App prefixes** (`/home`, `/chat`, `/workspace`, `/studio`) — requires any valid user
4. **Onboarding prefix** (`/welcome`, `/profile`, `/use-case`) — blocks if `onboarding_completed=true`

## Audit trail

Every privilege-sensitive action emits an audit log entry via `record_audit(...)`:

| Action | Trigger |
|--------|---------|
| `user.role_change` | PATCH /admin/users/{id} changes role |
| `user.deactivate` | Admin deactivates a user |
| `user.reactivate` | Admin reactivates a user |
| `user.soft_delete` | Admin soft-deletes a user |
| `feature_flag.toggle` | Super toggles a flag |

Audit log is visible at `/super/roles` (audit log feed panel).

## Safety guards

- A super-admin cannot demote themselves (self-demotion guard)
- A super-admin cannot deactivate or delete themselves
- The last super-admin account cannot be demoted (platform lock-out guard)

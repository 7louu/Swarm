---
title: Frontend
order: 1
tags: [frontend, nextjs, react, typescript]
summary: Next.js App Router structure, feature folders, state management, and design system.
audience: engineer
last_updated: "2026-05-23"
---

# Frontend

The web app is a **Next.js 16 App Router** application in the `webapp/` folder, using TypeScript, Tailwind CSS, shadcn/ui components, and TanStack Query for server state.

## Route groups

```
webapp/src/app/
  (public)/           login, signup, verify/[token], auth/callback
  (onboarding)/       welcome, profile, use-case, integrations, done
  (app)/              home, chat/[sessionId], workspace/**, studio/**
  (admin)/            users, admin (analytics dashboard)
  (super)/            flags, roles, docs/**
```

Route groups are Next.js directories wrapped in `(parens)`. They share a layout but the group name does not appear in the URL.

## Feature folder structure

Each domain lives in `webapp/src/features/{domain}/`:

```
features/chat/
  api.ts          # API calls (typed, uses lib/api.ts)
  queries.ts      # TanStack Query hooks (useQuery, useMutation)
  types.ts        # TypeScript interfaces matching Pydantic models
  components/     # React components (client or server)
  lib/            # Domain-specific utilities (ws.ts, formatters.ts)
```

This pattern ensures that page files stay thin: they mostly compose feature components.

## API client (`lib/api.ts`)

A thin `fetch` wrapper that:
- Prepends the backend base URL
- Sets `credentials: "include"` for cookie auth
- On 401, calls `POST /api/auth/refresh` exactly once, then retries
- Throws `ApiError` with `status` and `message` fields on failure

Usage:
```ts
import { api } from "@/lib/api"

const data = await api.get<MyResponse>("/api/resource")
await api.post<CreateRequest, MyResponse>("/api/resource", body)
```

## State management

| Concern | Tool | Location |
|---------|------|---------|
| Server state (API data) | TanStack Query v5 | `features/*/queries.ts` |
| Global auth state | React Context | `hooks/use-auth.tsx` |
| WebSocket session | Module-level pool | `features/chat/lib/ws.ts` |
| Form state | React `useState` | Local to form components |

No global store (no Zustand, no Redux). Auth context is the only global React state.

## WebSocket chat

Chat turns run over a WebSocket (`/api/chat/ws/{sessionId}`). The `ws.ts` module maintains a **singleton pool** (`wsPool: Map<sessionId, PoolEntry>`) so multiple renders share the same socket.

`openWsStream({sessionId, payload, signal})` returns an async generator that yields typed WS frames. The `queries.ts` mutation `runWsTurn` drives the stream and applies optimistic updates (provisional message bubble while streaming).

## Markdown rendering

Chat messages and docs sections are rendered via `react-markdown` with:
- `remark-gfm` for tables and strikethrough
- Custom `code` component that detects `language-mermaid` and renders `<MermaidBlock>`
- `MermaidBlock` dynamically imports `mermaid` (client-only) and uses `React.useId()` for stable SSR-safe diagram IDs

## Design system

- **Base**: shadcn/ui (Radix UI primitives + Tailwind)
- **Icons**: Lucide React
- **Avatars**: DiceBear 9.x (seeded SVG, no uploads)
- **Animations**: `tailwindcss-animate` + Framer Motion in select places
- **Charts**: Custom inline SVG (analytics dashboard) — no chart library

## Key files

| File | Purpose |
|------|---------|
| `webapp/src/proxy.ts` | Middleware: edge JWT validation + role gating |
| `webapp/src/lib/api.ts` | Typed fetch client with silent refresh |
| `webapp/src/lib/jwt.ts` | Edge-safe JWT decode (no verify — middleware only) |
| `webapp/src/hooks/use-auth.tsx` | Auth context provider |
| `webapp/src/features/navigation/` | Sidebar nav items + responsive shell |
| `webapp/next.config.ts` | API proxy rewrites, image domains |

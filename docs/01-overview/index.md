---
title: Platform Overview
order: 1
tags: [overview, intro]
summary: What Swarm is, what it does, and how its three pillars fit together.
audience: engineer
last_updated: "2026-05-23"
---

# Swarm Multi-Agent Platform

Swarm is a multi-agent AI assistant platform built for teams that need structured, domain-specialist AI support without touching a single LLM API directly. Users interact via a real-time chat interface; under the hood a **supervisor orchestrator** routes each conversation to whichever specialist agent is most relevant.

## Three pillars

| Pillar | Path | Purpose |
|--------|------|---------|
| **Chat** | `/chat` | Real-time conversations with the 5-agent team |
| **Workspace** | `/workspace` | Browse and manage artifacts agents create (tickets, leads, projects, drafts) |
| **Studio** | `/studio` | Inspect agent personas, connect integrations, manage skills |

## The five agents

| Agent | Domain | External tool |
|-------|--------|---------------|
| Supervisor | Routing + orchestration | Groq (llama-3.1-8b-instant) |
| Tech Support | Helpdesk, tickets | HubSpot Tickets |
| Sales | Leads, CRM | HubSpot Contacts |
| Project Manager | Projects, tasks | Postgres |
| Marketing | Content drafts, scheduling | LinkedIn API |

## Channel support

- **Web App** — primary interface, WebSocket streaming
- **Chatwoot** — parallel support channel via webhook; same `_process_message()` core
- **n8n** — automated pipelines that call FastAPI endpoints for content generation triggers

## Key technology choices

| Concern | Choice | Why |
|---------|--------|-----|
| API | FastAPI (async, lifespan) | High throughput, native async, great DX |
| Orchestration | LangGraph supervisor graph | Deterministic routing, crash-resumable via checkpointer |
| LLM inference | Groq (cloud) | Fast inference, no GPU required in production |
| DB | PostgreSQL via SQLModel/SQLAlchemy | Type-safe ORM, Alembic migrations |
| Cache / history | Redis Stack | Conversation memory, session index, RAG L1 cache, pub/sub for notifications |
| Frontend | Next.js 16 + TanStack Query | SSR, file-based routing, optimistic UI |
| Auth | JWT (httpOnly cookies) + bcrypt | XSS-resistant, role-based, refresh-token flow |
| Observability | LangSmith | Per-turn traces, tool call logging |

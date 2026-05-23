---
title: Supervisor Orchestrator
order: 2
tags: [agents, supervisor, routing, langgraph]
summary: How the supervisor LLM decides which specialist to invoke and when to end a turn.
audience: engineer
last_updated: "2026-05-23"
---

# Supervisor Orchestrator

The supervisor is a dedicated LangGraph node that runs a **smaller, faster LLM** (default `llama-3.1-8b-instant` via Groq) to classify intent and route to the right specialist.

## Decision cycle

```mermaid
flowchart LR
    S([supervisor_node]) -- "route to specialist" --> A[specialist node]
    A -- "finish_turn / request_handoff" --> S
    S -- "no more hops or finish_turn" --> E([__end__])
```

Each cycle increments `hop_count`. When `hop_count >= MAX_HOPS` (6), the graph terminates without calling the LLM again.

## Supervisor LLM call

The system prompt (`prompts/system/supervisor.txt`) instructs the LLM to output exactly:

```json
{
  "next_agent": "tech_support | sales | project_manager | marketing | finish",
  "reasoning": "one sentence"
}
```

Any parse failure or unrecognised `next_agent` value falls back to `"finish"` — never crashes.

## Context fed to supervisor

`build_supervisor_context()` in `src/swarm/prompts/context.py` produces a `SupervisorContext` with:

- **Agent summaries** — brief description of each specialist's domain
- **Trail so far** — which agents ran this turn and their reasoning
- **Latest human message** — the raw user text
- **hop_count** — so the supervisor knows if it's running low on hops

## Two-model design

| Model slot | Default env var | Default value |
|-----------|----------------|---------------|
| Supervisor | `SWARM_GROQ_SUPERVISOR_MODEL` | `llama-3.1-8b-instant` |
| Specialist agents | `SWARM_GROQ_AGENT_MODEL` | `llama-3.3-70b-versatile` |

The supervisor uses a smaller model because its job is pure routing — no long-form generation. Specialists use the larger model for quality responses.

## LangSmith integration

Each turn passes a `run_name`, `tags`, and `metadata` dict into the LangGraph config so that every node call is captured as a child span in LangSmith:

```
tags: ["backend:groq", "surface:ws", "session:<8 chars>"]
metadata: {session_id, user_id, thread_id, swarm.surface}
```

Traces appear in the LangSmith project under `run_name="swarm.chat.turn"`.

## LangGraph checkpointer

The graph is compiled with a `langgraph-checkpoint-redis` checkpointer:

- **Purpose**: Durable graph state — if the server crashes mid-turn, a resume can reload from the last checkpoint
- **Source of truth**: Redis (`RedisStore`) remains the source of truth for conversation *history*; the checkpointer only stores *graph state*
- **TTL**: 1440 minutes (24 hours) with `refresh_on_read=True`

The checkpointer is attached at `app.state.agent_graph` compile time in `main.py` and passed `thread_id=session_id` per turn.

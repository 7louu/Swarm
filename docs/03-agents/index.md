---
title: Agent System
order: 1
tags: [agents, langgraph, supervisor, llm]
summary: How the five-node LangGraph supervisor graph orchestrates specialist agents.
audience: engineer
last_updated: "2026-05-23"
---

# Agent System

Swarm runs a **LangGraph `StateGraph`** with a supervisor orchestrator and four domain specialists. Every chat turn runs this graph; the supervisor decides which specialist handles the request and when to return control.

## Graph topology

```mermaid
stateDiagram-v2
    [*] --> supervisor
    supervisor --> tech_support
    supervisor --> sales
    supervisor --> project_manager
    supervisor --> marketing
    supervisor --> [*]
    tech_support --> supervisor
    sales --> supervisor
    project_manager --> supervisor
    marketing --> supervisor
```

All edges return to the supervisor — specialists never hand off directly to each other. The supervisor decides: call another specialist, or call `finish_turn()`.

## Key concepts

### AgentState
Shared mutable state across all nodes:

| Field | Type | Purpose |
|-------|------|---------|
| `messages` | `list[BaseMessage]` | Full conversation history (annotated with `add_messages`) |
| `current_agent` | `str` | Last active node name |
| `hop_count` | `int` | Number of specialist invocations this turn |
| `next_agent` | `str \| None` | Supervisor's routing decision |
| `agent_trail` | `list[TrailEntry]` | Live list of which agents ran and why (UI only) |

`add_messages` is a LangGraph built-in reducer that appends rather than replaces messages.

### MAX_HOPS
Hardcoded to **6** in `src/swarm/agents/supervisor.py`. If `hop_count >= MAX_HOPS`, the graph terminates regardless of supervisor output to prevent infinite loops.

### Handoff tools
Specialists call two marker tools that the supervisor intercepts:

| Tool | Signature | Meaning |
|------|-----------|---------|
| `finish_turn(summary)` | Returns nothing | "I am done, summarize and end" |
| `request_handoff(target_agent, reason, context_summary)` | Returns nothing | "Route to this specialist next" |

Neither tool performs actual work; they are **signals** consumed by the graph's routing logic.

## File map

| File | Responsibility |
|------|---------------|
| `src/swarm/agents/graph.py` | `build_supervisor_graph()` — assembles the StateGraph |
| `src/swarm/agents/supervisor.py` | `supervisor_node` — LLM call + routing + trail tracking |
| `src/swarm/agents/agent_node.py` | `execute_agent_node` — shared specialist runner |
| `src/swarm/agents/handoff_tools.py` | `FinishTurnTool`, `RequestHandoffTool` |
| `src/swarm/agents/registry.py` | `AGENT_REGISTRY` — maps names to `AgentSpec` |

## Streaming event protocol

In WebSocket mode the server emits these events per turn:

| Event | Payload | When |
|-------|---------|------|
| `ack` | `{session_id}` | Turn accepted |
| `supervisor_decision` | `{next_agent, reasoning, hop}` | Supervisor finishes LLM call |
| `agent_started` | `{agent}` | Before specialist node executes |
| `token` | `{agent, content, run_id}` | Each streaming LLM token |
| `final` | `{content, agent, session_id}` | Specialist final answer |
| `done` | `{session_id}` | Turn complete |
| `error` | `{message, code}` | Unrecoverable error |
| `interrupt` | `{question}` | HITL prompt (Marketing agent) |

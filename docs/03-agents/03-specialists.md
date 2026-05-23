---
title: Specialist Agents
order: 3
tags: [agents, specialists, tools, llm]
summary: The four domain specialists, their tools, and how they execute inside the graph.
audience: engineer
last_updated: "2026-05-23"
---

# Specialist Agents

All four specialists share the same execution scaffold (`execute_agent_node` in `agent_node.py`) and differ only in their system prompt and bound tools.

## Execution scaffold

```
1. Retrieve RAG context (Qdrant L2 → Redis full-text L1 → None)
2. Build prompt: SystemMessage(prompt) + conversation history + HumanMessage
3. Bind tools: llm.bind_tools(tools)
4. Invoke LLM: llm_with_tools.ainvoke(messages)
5. If tool_calls present: execute each tool via ToolRegistry
6. Append results; loop back to LLM (tool loop, max 5 iterations)
7. Emit final AIMessage; return Command(goto="supervisor")
```

## Agent registry

Defined in `src/swarm/agents/registry.py`:

| Agent name | Display name | System prompt file |
|-----------|--------------|-------------------|
| `tech_support` | Tech Support | `prompts/system/tech_support.txt` |
| `sales` | Sales | `prompts/system/sales.txt` |
| `project_manager` | Project Manager | `prompts/system/project_manager.txt` |
| `marketing` | Marketing | `prompts/system/marketing.txt` |

## Tools per agent

### Tech Support
| Tool | What it does |
|------|-------------|
| `create_ticket` | Creates a HubSpot ticket (default pipeline) |
| `update_ticket` | Updates status / notes on existing ticket |
| `list_tickets` | Fetches open tickets for the user |
| `kb_search` | Queries Qdrant knowledge base |

### Sales
| Tool | What it does |
|------|-------------|
| `create_lead` | Creates a HubSpot Contact |
| `update_lead` | Updates status / notes |
| `qualify_lead` | Sets lifecycle stage / lead status |
| `list_leads` | Cursor-paginated lead list |

### Project Manager
| Tool | What it does |
|------|-------------|
| `create_project` | DB-backed project + tasks |
| `list_projects` | All projects for the user |
| `create_task` | Task under a project |
| `update_task_status` | Marks task done/in_progress |

### Marketing
| Tool | What it does |
|------|-------------|
| `draft_content` | Creates a ContentDraft (HITL review gated) |
| `schedule_post` | Creates a CompanyEvent for scheduled publish |
| `post_to_linkedin` | Publishes approved draft to LinkedIn via OAuth |

## RAG retrieval

Before the LLM call, `_retrieve_knowledge()` runs:

1. **L1 cache** — `redis_store.get_rag_cache(sha256[:16] of last user message)`
   Hit: return cached results immediately
2. **L2 Qdrant** — similarity search in the agent's domain collection (support / sales / marketing)
   Hit: store in Redis L1 cache (TTL 3600s); return results
3. **Full-text fallback** — Redis `FT.SEARCH` on the KB index (max 1500 chars)
4. **None** — agent runs without KB context

## Human-in-the-loop (HITL)

The Marketing agent may pause mid-turn to ask for user approval before posting to LinkedIn. When this occurs:

1. LangGraph emits an `interrupt` event with a clarifying question
2. The WS server sends `{type: "interrupt", question: "..."}` to the client
3. The frontend renders a dismissable `HitlPromptBubble`
4. User responds (or clicks "Dismiss" which sends `"__swarm_dismiss__"` sentinel)
5. WS receives `{type: "resume", user_response: "..."}` and resumes the graph

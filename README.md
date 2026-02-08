# 🐝 Swarm — Multi-Agent Conversational AI Platform

A **AI Multi-Agent Conversational Platform** built on **Swarm Intelligence** and **Mixture of Experts (MoE)** principles. This is not a simple chatbot — it's an **autonomous multi-agent ecosystem** where specialized AI agents collaborate to handle complex customer workflows.

---

## 🎯 System Goal

Build a **modular, scalable conversational AI platform** where:

- Multiple **specialized AI agents** handle different domains
- A **Router/Supervisor Agent** orchestrates conversations
- Agents can **reason, retrieve knowledge (RAG), act via APIs**, and evolve to **KAG (Knowledge-Augmented Generation)**
- System supports **shared memory**, **tool usage**, and **future fine-tuning**

---

## 🤖 Agent Descriptions

### 1️⃣ Router Agent (Supervisor)
The central orchestrator responsible for:
- **Intent classification** — Understanding what the user needs
- **Agent selection** — Routing to the appropriate specialist
- **Ambiguity handling** — Clarifying unclear requests
- **Transfer management** — Seamless handoffs between agents

### 2️⃣ Support Agent
Handles customer support and technical issues:
- Technical troubleshooting and debugging help
- Product issue resolution
- Ticket creation and tracking via API
- Error code lookup and explanation

**Knowledge Sources:** Support documentation, error code tables, troubleshooting flows

### 3️⃣ Sales Agent
Handles sales and lead management:
- Lead qualification and scoring
- Product explanation and demos
- Objection handling
- **HubSpot CRM** updates and pipeline management
- Contact creation and deal tracking

**Knowledge Sources:** Product catalog, sales scripts, pricing logic, competitor comparisons

**Integrations:** HubSpot CRM (contacts, deals, pipeline stages)

### 4️⃣ Project Manager Agent
Handles project coordination:
- Task planning and breakdown
- Project tracking and status updates
- Meeting scheduling
- Deadline and dependency management

**Knowledge Sources:** Project workflows, timelines, task templates, team structures

---

## 🛠️ Technology Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| **LLM Orchestration** | LangChain / LangGraph | Agent workflows, chains, multi-agent routing |
| **Workflow Automation** | n8n | External workflows, webhooks, background jobs |
| **LLMs** | OpenAI GPT-4, Anthropic Claude | Reasoning, generation, decision-making |
| **Vector Database** | Qdrant | Semantic search, RAG retrieval |
| **Memory Store** | Redis | Session memory, conversation history, shared state |
| **CRM** | HubSpot | Contact management, deals, pipeline tracking |
| **API Framework** | FastAPI | REST API, WebSocket support |
| **Observability** | OpenTelemetry, Structlog | Tracing, structured logging |
| **Configuration** | Pydantic Settings | Type-safe environment config |
| **Testing** | Pytest | Unit, integration, e2e tests |

---
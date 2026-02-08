# 🐝 Swarm — Multi-Agent Conversational AI Platform

A production-level **AI Multi-Agent Conversational Platform** built on **Swarm Intelligence** and **Mixture of Experts (MoE)** principles. This is not a simple chatbot — it's an **autonomous multi-agent ecosystem** where specialized AI agents collaborate to handle complex customer workflows.

---

## 🎯 System Goal

Build a **modular, scalable conversational AI platform** where:

- Multiple **specialized AI agents** handle different domains
- A **Router/Supervisor Agent** orchestrates conversations
- Agents can **reason, retrieve knowledge (RAG), act via APIs**, and evolve to **KAG (Knowledge-Augmented Generation)**
- System supports **shared memory**, **tool usage**, and **future fine-tuning**

---

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         USER INPUT                              │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      API LAYER (FastAPI)                        │
│              /chat  •  /ws/chat  •  /health  •  /ready          │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                   LANGGRAPH ORCHESTRATION                       │
│         Conversation Graph  •  Routing Graph  •  Nodes          │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                       ROUTER AGENT                              │
│        Intent Classification  •  Agent Selection  •  Transfer   │
└─────────────────────────────────────────────────────────────────┘
                                │
            ┌───────────────────┼───────────────────┐
            ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│  SUPPORT AGENT  │ │   SALES AGENT   │ │    PM AGENT     │
│                 │ │                 │ │                 │
│ • Troubleshoot  │ │ • Qualify Leads │ │ • Task Planning │
│ • Create Tickets│ │ • Explain Prods │ │ • Scheduling    │
│ • Error Lookup  │ │ • Handle Object │ │ • Status Update │
└─────────────────┘ └─────────────────┘ └─────────────────┘
            │                   │                   │
            └───────────────────┼───────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                        SERVICE LAYER                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │  KNOWLEDGE  │  │   MEMORY    │  │      INTEGRATIONS       │  │
│  │  (Qdrant)   │  │   (Redis)   │  │   (LLMs, CRM, APIs)     │  │
│  │             │  │             │  │                         │  │
│  │ • RAG       │  │ • Session   │  │ • OpenAI / Anthropic    │  │
│  │ • Embeddings│  │ • History   │  │ • HubSpot CRM           │  │
│  │ • Indexing  │  │ • Shared    │  │ • Ticketing Systems     │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    WORKFLOW AUTOMATION (n8n)                    │
│  External Workflows  •  Webhooks  •  Background Jobs            │
│  • Ticket Creation   • CRM Updates   • Email/Slack Integration  │
└─────────────────────────────────────────────────────────────────┘
```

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

## 📁 Project Structure

```
Swarm/
├── pyproject.toml              # Project config, dependencies, build settings
├── .env.example                # Template for environment variables
├── docker-compose.yml          # Local services: Redis, Qdrant
├── Makefile                    # Dev commands: test, lint, run, format
├── README.md                   # This file
├── .gitignore                  # Git ignore rules
│
├── src/swarm/                  # 📦 MAIN PACKAGE
│   │
│   ├── agents/                 # 🤖 AGENT DEFINITIONS
│   │   ├── __init__.py         #    Exports all agent classes
│   │   ├── base.py             #    BaseAgent abstract class with:
│   │   │                       #    - execute() method
│   │   │                       #    - Shared state schema (AgentState)
│   │   │                       #    - Lifecycle hooks (on_enter, on_exit)
│   │   │                       #    - Tool binding interface
│   │   ├── router_agent.py     #    RouterAgent: intent classification,
│   │   │                       #    confidence scoring, agent selection,
│   │   │                       #    ambiguity resolution, transfer logic
│   │   ├── support_agent.py    #    SupportAgent: troubleshooting flows,
│   │   │                       #    ticket creation, error lookup,
│   │   │                       #    escalation handling
│   │   ├── sales_agent.py      #    SalesAgent: lead qualification,
│   │   │                       #    product recommendations, objection
│   │   │                       #    handling, CRM integration
│   │   └── pm_agent.py         #    PMAgent: task breakdown, scheduling,
│   │                           #    status tracking, deadline management
│   │
│   ├── graphs/                 # 🔀 LANGGRAPH WORKFLOWS
│   │   ├── __init__.py         #    Exports compiled graphs
│   │   ├── conversation_graph.py   # Main conversation flow:
│   │   │                       #    user input → router → specialist →
│   │   │                       #    tools → response → (loop or end)
│   │   ├── routing_graph.py    #    Intent classification subgraph:
│   │   │                       #    analyze → classify → confidence check →
│   │   │                       #    select agent or ask clarification
│   │   └── nodes/              #    Individual graph node implementations
│   │       ├── __init__.py
│   │       ├── router_node.py  #    Router decision node with state updates
│   │       ├── agent_nodes.py  #    Specialized agent execution nodes
│   │       └── tool_node.py    #    Tool execution with error handling
│   │
│   ├── tools/                  # 🔧 TOOL/ACTION DEFINITIONS
│   │   ├── __init__.py         #    Tool registry, discovery, exports
│   │   ├── base.py             #    BaseTool protocol, input validation,
│   │   │                       #    output formatting, error wrapping
│   │   ├── knowledge_search.py #    RAG retrieval tool:
│   │   │                       #    - Queries Qdrant vector store
│   │   │                       #    - Filters by agent domain
│   │   │                       #    - Returns formatted context
│   │   ├── ticket_tool.py      #    Support ticket operations:
│   │   │                       #    - create_ticket()
│   │   │                       #    - update_ticket()
│   │   │                       #    - get_ticket_status()
│   │   ├── crm_tool.py         #    CRM operations:
│   │   │                       #    - get_contact()
│   │   │                       #    - update_lead()
│   │   │                       #    - log_activity()
│   │   ├── calendar_tool.py    #    Calendar operations:
│   │   │                       #    - check_availability()
│   │   │                       #    - schedule_meeting()
│   │   │                       #    - send_invite()
│   │   └── project_tool.py     #    Project management:
│   │                           #    - create_task()
│   │                           #    - update_status()
│   │                           #    - get_project_summary()
│   │
│   ├── knowledge/              # 📚 RAG / KNOWLEDGE LAYER
│   │   ├── __init__.py         #    Exports retriever, indexer, embeddings
│   │   ├── retriever.py        #    QdrantRetriever class:
│   │   │                       #    - Semantic search with score thresholds
│   │   │                       #    - Metadata filtering (by agent, doc type)
│   │   │                       #    - Reranking support
│   │   │                       #    - Hybrid search (dense + sparse)
│   │   ├── embeddings.py       #    Embedding model wrapper:
│   │   │                       #    - OpenAI embeddings
│   │   │                       #    - Local model support (future)
│   │   │                       #    - Batch processing
│   │   ├── indexer.py          #    Document ingestion pipeline:
│   │   │                       #    - Load documents
│   │   │                       #    - Chunk with overlap
│   │   │                       #    - Generate embeddings
│   │   │                       #    - Upsert to Qdrant
│   │   ├── chunker.py          #    Text splitting strategies:
│   │   │                       #    - Semantic chunking
│   │   │                       #    - Fixed-size with overlap
│   │   │                       #    - Document-aware (headers, sections)
│   │   └── sources/            #    Knowledge source connectors
│   │       ├── __init__.py
│   │       ├── documents.py    #    File loaders: PDF, Markdown, DOCX, TXT
│   │       └── web.py          #    Web ingestion: URLs, sitemaps, crawling
│   │
│   ├── memory/                 # 🧠 MEMORY MANAGEMENT
│   │   ├── __init__.py         #    Exports memory classes
│   │   ├── base.py             #    MemoryProtocol interface:
│   │   │                       #    - get(), set(), delete()
│   │   │                       #    - TTL support
│   │   │                       #    - Serialization
│   │   ├── conversation.py     #    ConversationMemory:
│   │   │                       #    - Message history (user + assistant)
│   │   │                       #    - Sliding window (last N messages)
│   │   │                       #    - Automatic summarization (long convos)
│   │   ├── session.py          #    SessionMemory:
│   │   │                       #    - User preferences
│   │   │                       #    - Extracted entities (name, email, etc.)
│   │   │                       #    - Current context and intent
│   │   └── shared.py           #    SharedMemory (Redis-backed):
│   │                           #    - Cross-agent state
│   │                           #    - User never repeats information
│   │                           #    - Namespaced keys per conversation
│   │
│   ├── state/                  # 📋 STATE SCHEMAS
│   │   ├── __init__.py         #    Exports all state models
│   │   ├── schemas.py          #    Pydantic state models:
│   │   │                       #    - AgentState: messages, context, current_agent
│   │   │                       #    - ConversationState: full conversation data
│   │   │                       #    - RoutingDecision: intent, confidence, target
│   │   │                       #    - ToolResult: output, error, metadata
│   │   └── checkpointer.py     #    State persistence:
│   │                           #    - Save/restore graph state
│   │                           #    - Replay conversations
│   │                           #    - Debug failed executions
│   │
│   ├── prompts/                # 💬 PROMPT TEMPLATES
│   │   ├── __init__.py         #    PromptManager class
│   │   ├── templates.py        #    Jinja2 template utilities:
│   │   │                       #    - render(template, **vars)
│   │   │                       #    - Variable injection
│   │   │                       #    - Conditional sections
│   │   └── system/             #    System prompts per agent
│   │       ├── router.jinja2   #    Router: classification rules, agent descriptions
│   │       ├── support.jinja2  #    Support: persona, tone, escalation rules
│   │       ├── sales.jinja2    #    Sales: persona, techniques, qualification criteria
│   │       └── pm.jinja2       #    PM: persona, planning approach, status formats
│   │
│   ├── api/                    # 🌐 API LAYER (FastAPI)
│   │   ├── __init__.py         #    FastAPI app factory
│   │   ├── main.py             #    App entry point:
│   │   │                       #    - Lifespan management (startup/shutdown)
│   │   │                       #    - Middleware registration
│   │   │                       #    - Router inclusion
│   │   ├── routes/             #    Route definitions
│   │   │   ├── __init__.py
│   │   │   ├── chat.py         #    Chat endpoints:
│   │   │                       #    - POST /chat (sync)
│   │   │                       #    - WebSocket /ws/chat (streaming)
│   │   │   ├── agents.py       #    Agent management:
│   │   │                       #    - GET /agents (list agents)
│   │   │                       #    - POST /agents/{id}/invoke (direct call)
│   │   │   └── health.py       #    Health checks:
│   │                           #    - GET /health (liveness)
│   │                           #    - GET /ready (readiness with dependencies)
│   │   ├── schemas.py          #    Request/response Pydantic models:
│   │   │                       #    - ChatRequest, ChatResponse
│   │   │                       #    - AgentInfo, HealthStatus
│   │   ├── dependencies.py     #    FastAPI dependency injection:
│   │   │                       #    - get_orchestrator()
│   │   │                       #    - get_memory()
│   │   │                       #    - get_settings()
│   │   └── middleware.py       #    Middleware:
│   │                           #    - Authentication
│   │                           #    - Request logging
│   │                           #    - Conversation context injection
│   │                           #    - Error handling
│   │
│   ├── integrations/           # 🔌 EXTERNAL SERVICE CLIENTS
│   │   ├── __init__.py         #    Exports all clients
│   │   ├── qdrant.py           #    Qdrant client wrapper:
│   │   │                       #    - Connection pooling
│   │   │                       #    - Collection management
│   │   │                       #    - Health checks
│   │   ├── redis.py            #    Redis client wrapper:
│   │   │                       #    - Connection pooling
│   │   │                       #    - JSON serialization
│   │   │                       #    - Pub/sub support
│   │   └── llm/                #    LLM provider implementations
│   │       ├── __init__.py     #    LLMProvider protocol
│   │       ├── base.py         #    Abstract LLM interface:
│   │       │                   #    - complete(), stream()
│   │       │                   #    - Token counting
│   │       │                   #    - Error handling
│   │       ├── openai.py       #    OpenAI client:
│   │       │                   #    - GPT-4, GPT-4o
│   │       │                   #    - Embeddings (text-embedding-3)
│   │       │                   #    - Function calling
│   │       └── anthropic.py    #    Anthropic client:
│   │                           #    - Claude 3.5 Sonnet, Claude 3 Opus
│   │                           #    - Tool use
│   │
│   ├── events/                 # 📨 EVENT-DRIVEN COMMUNICATION
│   │   ├── __init__.py         #    Exports EventBus
│   │   ├── bus.py              #    In-process event bus:
│   │   │                       #    - Async publish/subscribe
│   │   │                       #    - Type-based routing
│   │   │                       #    - Agent-to-agent messaging
│   │   ├── messages.py         #    Event message types:
│   │   │                       #    - AgentMessage dataclass
│   │   │                       #    - Event type constants
│   │   │                       #    - Correlation IDs
│   │   └── handlers.py         #    Common event handlers:
│   │                           #    - Logging handler
│   │                           #    - Metrics handler
│   │                           #    - State sync handler
│   │
│   ├── core/                   # ⚙️ CORE UTILITIES
│   │   ├── __init__.py         #    Exports config, logger, exceptions
│   │   ├── config.py           #    Settings management:
│   │   │                       #    - pydantic-settings based
│   │   │                       #    - Environment variable loading
│   │   │                       #    - Validation and defaults
│   │   ├── logging.py          #    Logging configuration:
│   │   │                       #    - Structured logging (structlog)
│   │   │                       #    - OpenTelemetry tracing
│   │   │                       #    - Context propagation
│   │   ├── exceptions.py       #    Exception hierarchy:
│   │   │                       #    - SwarmError (base)
│   │   │                       #    - AgentError, LLMError
│   │   │                       #    - RateLimitError, ToolExecutionError
│   │   │                       #    - KnowledgeRetrievalError
│   │   ├── retry.py            #    Resilience patterns:
│   │   │                       #    - Retry with exponential backoff
│   │   │                       #    - Circuit breaker
│   │   │                       #    - Timeout handling
│   │   ├── rate_limiter.py     #    Rate limiting:
│   │   │                       #    - Token bucket algorithm
│   │   │                       #    - Per-provider limits
│   │   │                       #    - Request queuing
│   │   └── constants.py        #    Project constants:
│   │                           #    - Model names
│   │                           #    - Default values
│   │                           #    - Agent identifiers
│   │
│   └── utils/                  # 🛠️ SHARED UTILITIES
│       ├── __init__.py
│       ├── text.py             #    Text processing:
│       │                       #    - Sanitization
│       │                       #    - Truncation
│       │                       #    - Formatting
│       ├── tokens.py           #    Token utilities:
│       │                       #    - Token counting (tiktoken)
│       │                       #    - Budget management
│       │                       #    - Context window fitting
│       └── validators.py       #    Input validation:
│                               #    - Message validation
│                               #    - Config validation
│                               #    - Schema checks
│
├── config/                     # 📁 CONFIGURATION FILES
│   ├── agents.yaml             #    Agent definitions:
│   │                           #    - Role, goal, backstory
│   │                           #    - Assigned tools
│   │                           #    - Knowledge domains
│   ├── tools.yaml              #    Tool configurations:
│   │                           #    - API endpoints
│   │                           #    - Rate limits
│   │                           #    - Timeouts
│   └── settings/               #    Environment-specific settings
│       ├── development.yaml    #    Local dev overrides
│       ├── staging.yaml        #    Staging environment
│       └── production.yaml     #    Production settings
│
├── tests/                      # 🧪 TEST SUITE
│   ├── conftest.py             #    Pytest fixtures:
│   │                           #    - Mock LLM, memory, vector store
│   │                           #    - Test settings
│   │                           #    - Agent factories
│   ├── unit/                   #    Unit tests (isolated, fast)
│   │   ├── agents/             #    Agent logic tests
│   │   ├── tools/              #    Tool execution tests
│   │   ├── knowledge/          #    Retrieval logic tests
│   │   └── memory/             #    Memory operations tests
│   ├── integration/            #    Integration tests (with dependencies)
│   │   ├── test_conversation_flow.py  # Full conversation tests
│   │   └── test_api.py         #    API endpoint tests
│   └── e2e/                    #    End-to-end tests
│       └── test_full_workflow.py  # Complete user scenarios
│
├── scripts/                    # 📜 UTILITY SCRIPTS
│   ├── seed_knowledge.py       #    Ingest documents into Qdrant:
│   │                           #    - Load from docs folder
│   │                           #    - Chunk and embed
│   │                           #    - Tag by domain
│   ├── benchmark.py            #    Performance benchmarks:
│   │                           #    - Latency measurements
│   │                           #    - Throughput tests
│   │                           #    - Memory profiling
│   └── export_conversations.py #    Export for fine-tuning:
│                               #    - Format as training data
│                               #    - Filter by quality
│                               #    - Anonymize PII
│
└── docs/                       # 📖 DOCUMENTATION
    ├── architecture.md         #    System architecture deep-dive
    ├── agents.md               #    Agent design and customization guide
    ├── api.md                  #    API reference documentation
    └── deployment.md           #    Deployment and operations guide
```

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

## 🔄 n8n Workflow Automation

### Overview

This project uses **n8n as the external workflow automation layer** to handle backend workflows and system integrations outside the AI reasoning loop.

### Responsibilities

n8n is responsible for:

- **Executing backend workflows** triggered by AI agents via webhook calls
- **Handling integrations** with external systems via APIs
- **Managing complex automations:**
  - Ticket creation flows
  - CRM updates (HubSpot)
  - Scheduling automations
  - Email/Slack notifications
  - Webhook-triggered processes
- **Running long-lived or background jobs** outside the LLM reasoning loop

### Agent → n8n Integration Pattern

AI agents (via LangChain/LangGraph) call **n8n webhooks as tools** to perform system actions:

```
┌─────────────────┐
│  Sales Agent    │
│  (LangGraph)    │
└────────┬────────┘
         │
         │ Tool Call: create_hubspot_contact()
         ▼
┌─────────────────┐
│  n8n Webhook    │  ← Receives payload from agent
│  Endpoint       │
└────────┬────────┘
         │
         │ Execute workflow
         ▼
┌─────────────────┐
│  HubSpot API    │  ← Create contact, update deal
│  Integration    │
└─────────────────┘
```

### When to Use n8n vs Direct API Calls?

| Use n8n When: | Use Direct API Calls When: |
|---------------|---------------------------|
| Workflow requires multiple API calls in sequence | Simple single API operation |
| Need error handling, retries, fallbacks | Agent needs immediate response |
| Long-running or background processes | Real-time data retrieval |
| Webhook responses from external systems | Synchronous operations |
| Complex data transformations | Straightforward request/response |

### Example n8n Workflows

1. **Create Support Ticket**
   - Receive webhook from Support Agent
   - Validate and enrich data
   - Create ticket in system (Jira, Zendesk)
   - Send confirmation email
   - Return ticket ID to agent

2. **Update HubSpot Deal**
   - Receive webhook from Sales Agent
   - Fetch existing contact/deal
   - Update deal stage and properties
   - Log activity timeline
   - Trigger follow-up email sequence

3. **Schedule Meeting**
   - Receive webhook from PM Agent
   - Check calendar availability
   - Create calendar event
   - Send invites to participants
   - Return meeting link

---

## 🏢 HubSpot CRM Integration

### Overview

The **Sales Agent** integrates with **HubSpot** as the primary CRM platform for managing customer relationships and sales pipeline.

### HubSpot Capabilities

The Sales Agent can:

- **Contact Management**
  - Create new contacts with email, name, company
  - Update contact properties (phone, role, notes)
  - Search and retrieve contact information
  - Add tags and segmentation

- **Deal Management**
  - Create deals and associate with contacts
  - Update deal stages in pipeline
  - Set deal amount and close date
  - Track deal progress

- **Activity Logging**
  - Log calls, emails, meetings
  - Add notes to contact timeline
  - Track interaction history

- **Pipeline Operations**
  - Retrieve pipeline stages
  - Move deals between stages
  - Get deal summaries and forecasts

### Integration Approach

HubSpot integrations are implemented as:

1. **Agent Tools** (Direct API calls via `src/swarm/tools/crm_tool.py`)
   - For simple, synchronous operations
   - Get contact info, search contacts
   - Quick property updates

2. **n8n Workflows** (Complex operations)
   - For multi-step processes
   - Deal creation with enrichment
   - Email sequence triggers
   - Webhook-based updates

### Example: Sales Agent → HubSpot Flow

```python
# Sales Agent detects qualified lead
result = await agent.use_tool(
    "create_hubspot_contact",
    email="john@example.com",
    firstname="John",
    lastname="Doe",
    company="Acme Corp",
    lifecycle_stage="lead"
)

# n8n workflow:
# 1. Creates contact in HubSpot
# 2. Creates deal in pipeline
# 3. Assigns to sales rep
# 4. Triggers welcome email sequence
# 5. Returns contact_id and deal_id to agent

# Agent continues conversation with context
await agent.respond(
    f"I've created your profile in our system (Contact ID: {result['contact_id']}). "
    f"A sales representative will reach out within 24 hours."
)
```

### HubSpot API Configuration

**Required Environment Variables:**

```bash
SWARM_HUBSPOT_API_KEY=your-hubspot-private-app-key
SWARM_HUBSPOT_PORTAL_ID=your-portal-id
```

**HubSpot OAuth (Optional for user-specific actions):**

```bash
SWARM_HUBSPOT_CLIENT_ID=your-client-id
SWARM_HUBSPOT_CLIENT_SECRET=your-client-secret
SWARM_HUBSPOT_REDIRECT_URI=https://your-domain.com/oauth/callback
```

---

## 🧠 Knowledge System Roadmap

### Phase 1 — RAG (Current)
- Documents chunked, embedded, stored in Qdrant
- Each agent retrieves domain-specific knowledge
- Retrieved context injected into LLM prompts

### Phase 2 — KAG (Future)
- Add structured knowledge: tables, graphs, relationships
- LLM uses both retrieved text (RAG) + structured data (KAG)
- Entity linking and relationship reasoning

---

## 🎯 Fine-Tuning Strategy

Fine-tuning is **behavioral + domain-specific**, not general knowledge:

| Training Data | Purpose |
|--------------|---------|
| Support Q&A examples | Domain accuracy, resolution patterns |
| Sales conversations | Qualification flows, objection handling |
| PM scenarios | Task breakdown, status communication |
| Routing examples | Query → correct agent mapping |

**Approach:**
1. Start with prompt engineering + RAG
2. Collect high-quality conversation data
3. Lightweight supervised fine-tuning for tone and consistency

---

## ⚙️ System Requirements

- **Modular architecture** — Agents are replaceable and independently testable
- **Low latency retrieval** — Sub-second knowledge lookup
- **Stateless backend** — Redis handles all state
- **Clear separation** between:
  - Reasoning (LLM)
  - Knowledge (Qdrant)
  - Memory (Redis)
  - Actions (APIs/Tools)

---

## 🚀 Getting Started

### Prerequisites

- Python 3.11+
- Docker & Docker Compose
- OpenAI API key (or Anthropic)

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd SWARM

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -e .

# Copy environment template
cp .env.example .env
# Edit .env with your API keys
```

### Start Local Services

```bash
# Start Redis and Qdrant
docker-compose up -d

# Verify services are running
docker-compose ps
```

### Run the Application

```bash
# Start the API server
make run

# Or directly
uvicorn swarm.api.main:app --reload --host 0.0.0.0 --port 8000
```

### Run Tests

```bash
# All tests
make test

# Unit tests only
pytest tests/unit

# With coverage
pytest --cov=swarm tests/
```

---

## 📝 Development Commands

```bash
make run        # Start development server
make test       # Run all tests
make lint       # Run linter (ruff)
make format     # Format code (ruff format)
make typecheck  # Run type checker (mypy)
make clean      # Clean build artifacts
```

---

## 🔒 Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| `SWARM_OPENAI_API_KEY` | OpenAI API key | Yes |
| `SWARM_ANTHROPIC_API_KEY` | Anthropic API key | No |
| `SWARM_REDIS_URL` | Redis connection URL | Yes |
| `SWARM_QDRANT_URL` | Qdrant server URL | Yes |
| `SWARM_DEFAULT_MODEL` | Default LLM model | No |
| `SWARM_LOG_LEVEL` | Logging level | No |
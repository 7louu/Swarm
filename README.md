<div align="center">
  <img src="webapp/public/swarm_full_logo.png" alt="Swarm Logo" width="70%" />
  <h1>Swarm</h1>
  <p>Multi-Agent Conversational AI Platform</p>
</div>

---

## Overview

Swarm is a multi-agent conversational AI platform where specialized AI agents collaborate in real time to handle complex, multi-domain workflows. Instead of a single chatbot, conversations are orchestrated by a Supervisor that routes requests to the right specialist, manages handoffs between agents, and maintains a full collaboration trail visible to the user.

---

## Agents

<p align="center">
  <img src="webapp/public/agents_intro.png" alt="Swarm Agent Graph" width="75%" />
</p>

- **Supervisor** — routes every message to the right specialist. Never replies directly.
- **Tech Support** — handles technical issues and errors. Creates and tracks tickets in HubSpot.
- **Sales** — handles pricing, demos, and lead qualification. Manages leads in HubSpot.
- **Project Manager** — handles tasks, sprints, and deadlines. Creates and updates items in Jira.
- **Marketing** — drafts content and publishes LinkedIn posts through an approval workflow.

---

## Technology Stack

**Orchestration & AI**

![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?style=flat-square&logo=langgraph&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![LangSmith](https://img.shields.io/badge/LangSmith-1C3C3C?style=flat-square&logo=langchain&logoColor=white)
![Hugging Face](https://img.shields.io/badge/Hugging%20Face-FFD21E?style=flat-square&logo=huggingface&logoColor=black)
![Qdrant](https://img.shields.io/badge/Qdrant-DC244C?style=flat-square&logoColor=white)

**Backend**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Uvicorn](https://img.shields.io/badge/Uvicorn-2C2C2C?style=flat-square&logoColor=white)
![arq](https://img.shields.io/badge/arq-2C2C2C?style=flat-square&logoColor=white)

**Database & Storage**

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat-square&logo=redis&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-D71F00?style=flat-square&logoColor=white)
![Alembic](https://img.shields.io/badge/Alembic-6BA81E?style=flat-square&logoColor=white)

**Frontend**

![Next.js](https://img.shields.io/badge/Next.js-000000?style=flat-square&logo=nextdotjs&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind%20CSS-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white)
![shadcn/ui](https://img.shields.io/badge/shadcn%2Fui-000000?style=flat-square&logoColor=white)

**Integrations**

![HubSpot](https://img.shields.io/badge/HubSpot-FF7A59?style=flat-square&logo=hubspot&logoColor=white)
![Jira](https://img.shields.io/badge/Jira-0052CC?style=flat-square&logo=jira&logoColor=white)
![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=flat-square&logo=linkedin&logoColor=white)
![Google](https://img.shields.io/badge/Google-4285F4?style=flat-square&logo=google&logoColor=white)

**Auth**

![Google OAuth](https://img.shields.io/badge/Google%20OAuth-4285F4?style=flat-square&logo=google&logoColor=white)

**Tooling & CI**

![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-D7FF64?style=flat-square&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)
![GitLab CI](https://img.shields.io/badge/GitLab%20CI-FC6D26?style=flat-square&logo=gitlab&logoColor=white)

---

## Infrastructure

All services are defined in `docker-compose.yml`:

```
postgres:16          — primary database (healthcheck: pg_isready)
redis-stack-server   — Redis with modules for pub/sub and search
qdrant/qdrant        — vector database (healthcheck: /readyz)
```

The FastAPI backend and arq workers run outside Docker during development and connect to the containerized services.

---

## Getting Started

**1. Clone and set up environment**
```bash
git clone <repo>
cp .env.example .env
```
> Fill in `.env` — database, Redis, and a Groq API key are the minimum required.

**2. Start infrastructure**
```bash
swarm docker up postgres redis qdrant -d
```

**3. Install dependencies and apply migrations**
```bash
python -m venv .venv
# Windows
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -e .
alembic upgrade head
```

**4. Start the API**
```bash
swarm dev --reload
```

**5. Start the background worker** (separate terminal)
```bash
swarm worker
```

**6. Start the frontend** (separate terminal)
```bash
swarm webapp
```

---

## CLI

The `swarm` command is installed with the package (`pip install -e .`) and wraps all common dev tasks.
The following table displays examples of the commands we have :

| Command | Description |
|---------|-------------|
| `swarm dev [--port N] [--reload]` | Start the FastAPI server via Uvicorn |
| `swarm webapp [--port N]` | Start the Next.js dev server |
| `swarm db migrate` | Apply pending Alembic migrations |

---

## Code Quality and CI

### Lefthook (pre-commit)

Lefthook runs automatically on every `git commit`. Checks run in parallel:

- **ruff-check** — lints and auto-fixes all staged `.py` files
- **ruff-format** — formats all staged `.py` files and re-stages them
- **eslint** — lints all staged `webapp/**/*.{ts,tsx}` files
- **conventional-commit** — validates the commit message format against Conventional Commits

### GitLab CI

The pipeline runs on all merge requests and on every push to `main`. It has two sequential stages:

**lint** —
- Installs `ruff`, runs `ruff check src/ tests/` and `ruff format --check src/ tests/`
- Fails fast if any file is non-compliant

**test** —
- Installs the package via `pip install -e .`
- Runs `pytest -m "not gpu" tests/` (GPU tests are excluded — they require local CUDA hardware)

---
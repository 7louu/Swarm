import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from arq.connections import RedisSettings, create_pool
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langgraph.checkpoint.redis.aio import AsyncRedisSaver
from sqlalchemy import text

from swarm.agents.graph import build_supervisor_graph
from swarm.agents.tool_registry import ToolRegistry
from swarm.api.routes import admin as admin_routes
from swarm.api.routes import (
    agents,
    atlassian,
    auth,
    automation,
    chat,
    chatwoot_webhook,
    content,
    docs,
    drafts,
    events,
    feature_flags,
    google_calendar,
    hubspot,
    integrations,
    leads,
    linkedin,
    projects,
    studio,
    tasks,
    tickets,
)
from swarm.api.services.conversation import ConversationService
from swarm.api.services.docs import DocsService
from swarm.api.services.feature_flags import FeatureFlagService
from swarm.api.services.turn_registry import TurnRegistry
from swarm.database.config import get_config
from swarm.database.session import engine, session_factory
from swarm.integrations.atlassian.client import AtlassianClient
from swarm.integrations.atlassian.config import get_atlassian_config
from swarm.integrations.chatwoot.client import ChatwootClient
from swarm.integrations.chatwoot.config import get_chatwoot_config
from swarm.integrations.email.config import get_email_config
from swarm.integrations.email.service import EmailService
from swarm.integrations.google_calendar.client import GoogleCalendarClient
from swarm.integrations.google_calendar.config import get_google_calendar_config
from swarm.integrations.hubspot.client import HubspotClient
from swarm.integrations.hubspot.config import get_hubspot_config
from swarm.integrations.linkedin.client import LinkedinClient
from swarm.integrations.linkedin.config import get_linkedin_config
from swarm.integrations.llm.chat_model_factory import make_chat_model
from swarm.integrations.llm.config import LangSmithConfig, LLMIntegrationConfig
from swarm.integrations.llm.factory import make_llm_service
from swarm.integrations.llm.langsmith_observability import init_langsmith
from swarm.integrations.qdrant.client import QdrantService
from swarm.integrations.qdrant.config import get_qdrant_config
from swarm.knowledge.loader import KnowledgeLoader
from swarm.memory import RedisStore
from swarm.memory.config import get_redis_store_config
from swarm.prompts.context_builder import ContextBuilder

DEFAULT_CORS_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
]


def _resolve_cors_origins() -> list[str]:
    raw = os.environ.get("SWARM_CORS_ORIGINS", "").strip()
    if not raw:
        return DEFAULT_CORS_ORIGINS
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(app: FastAPI):
    _package_root = Path(__file__).resolve().parent.parent.parent
    init_langsmith(LangSmithConfig())
    db_engine = engine
    config = get_config()
    app.state.redis_pool = await create_pool(
        RedisSettings(
            host=config.redis_host,
            port=config.redis_port,
            password=config.redis_password,
        )
    )
    redis_store = RedisStore(get_redis_store_config())
    await redis_store.connect()
    app.state.redis_store = redis_store
    linkedin_config = get_linkedin_config()
    app.state.linkedin_client = LinkedinClient(
        linkedin_config.client_id,
        linkedin_config.client_secret,
        linkedin_config.redirect_uri,
    )
    try:
        google_calendar_config = get_google_calendar_config()
        app.state.google_calendar_client = GoogleCalendarClient(
            google_calendar_config.client_id,
            google_calendar_config.client_secret,
            google_calendar_config.redirect_uri,
        )
    except Exception as exc:
        logging.warning(
            "Google Calendar config missing/invalid; calendar integration disabled until env is set: %s",
            exc,
        )
        app.state.google_calendar_client = None
    try:
        hubspot_config = get_hubspot_config()
        app.state.hubspot_client = HubspotClient(
            hubspot_config.client_id,
            hubspot_config.client_secret,
            hubspot_config.redirect_uri,
        )
    except Exception as exc:
        logging.warning(
            "HubSpot config missing/invalid; ticket integration disabled until env is set: %s",
            exc,
        )
        app.state.hubspot_client = None
    try:
        atlassian_config = get_atlassian_config()
        app.state.atlassian_client = AtlassianClient(
            atlassian_config.client_id,
            atlassian_config.client_secret,
            atlassian_config.redirect_uri,
        )
    except Exception as exc:
        logging.warning(
            "Atlassian config missing/invalid; Jira integration disabled until env is set: %s",
            exc,
        )
        app.state.atlassian_client = None
    chatwoot_config = get_chatwoot_config()
    app.state.chatwoot_client = ChatwootClient(
        base_url=chatwoot_config.base_url,
        api_key=chatwoot_config.api_key,
        account_id=chatwoot_config.account_id,
    )
    llm_config = LLMIntegrationConfig()
    app.state.llm_service = make_llm_service(llm_config)
    app.state.llm_config = llm_config
    app.state.email_service = EmailService(get_email_config())
    knowledge_loader = KnowledgeLoader(knowledge_dir=str(_package_root / "knowledge"))
    app.state.knowledge_loader = knowledge_loader
    qdrant_config = get_qdrant_config()
    try:
        qdrant_service = QdrantService(config=qdrant_config)
        await asyncio.to_thread(qdrant_service.health_check)
    except Exception as exc:
        logging.warning("Qdrant unavailable at API startup: %s; running without RAG", exc)
        qdrant_service = None
    app.state.qdrant_service = qdrant_service
    redis_url = f"redis://:{config.redis_password}@{config.redis_host}:{config.redis_port}"
    try:
        checkpointer: AsyncRedisSaver | None = AsyncRedisSaver(
            redis_url=redis_url,
            ttl={"default_ttl": 1440, "refresh_on_read": True},
        )
        await checkpointer.asetup()
    except Exception as exc:
        logging.warning("LangGraph checkpointer unavailable: %s; running without checkpointer", exc)
        checkpointer = None
    app.state.checkpointer = checkpointer
    supervisor_llm = make_chat_model("supervisor", llm_config, llm_service=app.state.llm_service)
    app.state.supervisor_llm = supervisor_llm
    context_builder = ContextBuilder(knowledge_loader, templates_dir=str(_package_root / "prompts"))
    app.state.context_builder = context_builder
    tool_registry = ToolRegistry(
        session_factory=session_factory,
        qdrant_service=qdrant_service,
        linkedin_client=app.state.linkedin_client,
        hubspot_client=app.state.hubspot_client,
        atlassian_client=app.state.atlassian_client,
        google_calendar_client=app.state.google_calendar_client,
    )
    app.state.tool_registry = tool_registry
    agent_graph = build_supervisor_graph(checkpointer=checkpointer)
    app.state.agent_graph = agent_graph
    feature_flag_service = FeatureFlagService(session_factory=session_factory)
    app.state.feature_flag_service = feature_flag_service
    app.state.turn_registry = TurnRegistry()
    docs_service = DocsService()
    docs_service.set_app(app)
    docs_service.load()
    app.state.docs_service = docs_service
    app.state.conversation_service = ConversationService(
        redis_store=redis_store,
        agent_graph=agent_graph,
        context_builder=context_builder,
        supervisor_llm=supervisor_llm,
        tool_registry=tool_registry,
        llm_service=app.state.llm_service,
        llm_config=llm_config,
        qdrant_service=qdrant_service,
        chatwoot_client=app.state.chatwoot_client,
        feature_flag_service=feature_flag_service,
    )
    yield
    app.state.turn_registry.clear()
    await app.state.chatwoot_client.close()
    await app.state.linkedin_client.close()
    if app.state.hubspot_client is not None:
        await app.state.hubspot_client.close()
    if app.state.atlassian_client is not None:
        await app.state.atlassian_client.close()
    if app.state.google_calendar_client is not None:
        await app.state.google_calendar_client.close()
    if qdrant_service is not None:
        qdrant_service.close()
    if checkpointer is not None and getattr(checkpointer, "_owns_its_client", False):
        try:
            await checkpointer._redis.aclose()
        except Exception as exc:
            logging.warning("Failed to close checkpointer Redis client: %s", exc)
    await db_engine.dispose()
    await app.state.redis_pool.aclose()
    await app.state.redis_store.close()


app = FastAPI(
    title="Swarm API",
    description="API for Swarm, a framework for building and deploying AI agents.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_resolve_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"message": "Welcome to the Swarm API!"}


@app.get("/health")
async def health(request: Request):
    checks: dict[str, bool] = {}

    # Redis
    try:
        await asyncio.wait_for(request.app.state.redis_store.ping(), timeout=5.0)
        checks["redis"] = True
    except Exception:
        checks["redis"] = False

    # Database
    try:

        async def _db_ping() -> None:
            async with session_factory() as session:
                await session.execute(text("SELECT 1"))

        await asyncio.wait_for(_db_ping(), timeout=5.0)
        checks["database"] = True
    except Exception:
        checks["database"] = False

    # Qdrant
    qdrant = request.app.state.qdrant_service
    if qdrant is None:
        checks["qdrant"] = False
    else:
        try:
            await asyncio.wait_for(
                asyncio.to_thread(qdrant.health_check),
                timeout=5.0,
            )
            checks["qdrant"] = True
        except Exception:
            checks["qdrant"] = False

    # LLM backend (transformers, Ollama or Groq)
    try:
        checks["llm"] = await asyncio.wait_for(request.app.state.llm_service.ping(), timeout=5.0)
    except Exception:
        checks["llm"] = False

    healthy = all(checks.values())
    status_code = 200 if healthy else 503
    return JSONResponse(
        content={"status": "healthy" if healthy else "degraded", "checks": checks},
        status_code=status_code,
    )


app.include_router(auth.router, prefix="/api", tags=["Auth"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(chatwoot_webhook.router, prefix="/api", tags=["Chatwoot Webhook"])
app.include_router(events.router, prefix="/api", tags=["Events"])
app.include_router(content.router, prefix="/api", tags=["Content"])
app.include_router(feature_flags.router, prefix="/api", tags=["Feature Flags"])
app.include_router(drafts.router, prefix="/api", tags=["Drafts"])
app.include_router(linkedin.router, prefix="/api", tags=["LinkedIn"])
app.include_router(google_calendar.router, prefix="/api", tags=["Google Calendar"])
app.include_router(hubspot.router, prefix="/api", tags=["HubSpot"])
app.include_router(atlassian.router, prefix="/api", tags=["Atlassian"])
app.include_router(integrations.router, prefix="/api", tags=["Integrations"])
app.include_router(agents.router, prefix="/api", tags=["Agents"])
app.include_router(tickets.router, prefix="/api", tags=["Tickets"])
app.include_router(leads.router, prefix="/api", tags=["Leads"])
app.include_router(projects.router, prefix="/api", tags=["Projects"])
app.include_router(tasks.router, prefix="/api", tags=["Tasks"])
app.include_router(admin_routes.router, prefix="/api", tags=["Admin Users"])
app.include_router(studio.router, prefix="/api", tags=["Studio"])
app.include_router(automation.router, prefix="/api", tags=["Automation"])
app.include_router(docs.router, prefix="/api", tags=["Docs"])

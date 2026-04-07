from contextlib import asynccontextmanager

from arq.connections import RedisSettings, create_pool
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from swarm.api.routes import (
    chatwoot_webhook,
    content,
    drafts,
    events,
    linkedin,
    publish,
    telegram,
)
from swarm.api.services.conversation import ConversationService
from swarm.database.config import get_config
from swarm.database.session import engine
from swarm.integrations.chatwoot.client import ChatwootClient
from swarm.integrations.chatwoot.config import get_chatwoot_config
from swarm.integrations.linkedin.client import LinkedinClient
from swarm.integrations.linkedin.config import get_linkedin_config
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.service import LLMService
from swarm.integrations.telegram.client import TelegramClient
from swarm.integrations.telegram.config import get_telegram_config
from swarm.memory import RedisStore
from swarm.memory.config import get_redis_store_config
from swarm.prompts.context import SalesContext
from swarm.prompts.prompt_manager import PromptManager


@asynccontextmanager
async def lifespan(app: FastAPI):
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
    telegram_config = get_telegram_config()
    app.state.telegram_client = TelegramClient(bot_token=telegram_config.bot_token, chat_id=telegram_config.chat_id)
    await app.state.telegram_client.set_webhook(
        webhook_url=f"{telegram_config.webhook_url}/api/telegram/webhook",
        secret_token=telegram_config.webhook_secret,
    )
    chatwoot_config = get_chatwoot_config()
    app.state.chatwoot_client = ChatwootClient(
        base_url=chatwoot_config.base_url,
        api_key=chatwoot_config.api_key,
        account_id=chatwoot_config.account_id,
    )
    app.state.prompt_manager = PromptManager(templates_dir="src/swarm/prompts")
    app.state.system_prompt = app.state.prompt_manager.get_system_prompt(
        agent_name="sales",
        context=SalesContext.from_defaults(),  # we only have a sales agent for now
    )
    app.state.llm_service = LLMService(config=LLMIntegrationConfig())
    app.state.conversation_service = ConversationService(
        app.state.chatwoot_client, app.state.llm_service, app.state.system_prompt
    )
    yield
    await app.state.chatwoot_client.close()
    await app.state.linkedin_client.close()
    await app.state.telegram_client.close()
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
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"message": "Welcome to the Swarm API!"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


app.include_router(chatwoot_webhook.router, prefix="/api", tags=["Chatwoot Webhook"])
app.include_router(events.router, prefix="/api", tags=["Events"])
app.include_router(content.router, prefix="/api", tags=["Content"])
app.include_router(drafts.router, prefix="/api", tags=["Drafts"])
app.include_router(publish.router, prefix="/api", tags=["Publish"])
app.include_router(linkedin.router, prefix="/api", tags=["LinkedIn"])
app.include_router(telegram.router, prefix="/api", tags=["Telegram"])

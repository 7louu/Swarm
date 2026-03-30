from arq.connections import RedisSettings
from swarm.database.config import get_config
from swarm.workers.tasks.content_generation import content_generation
from swarm.workers.tasks.linkedin_publishing import linkedin_publishing
from swarm.integrations.llm.service import LLMService
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.linkedin.client import LinkedinClient
from swarm.integrations.linkedin.config import get_linkedin_config
from swarm.integrations.openclaw.client import OpenClawClient
from swarm.integrations.openclaw.config import get_openclaw_config
from swarm.database.session import session_factory, engine
from swarm.prompts.prompt_manager import PromptManager
async def on_startup(ctx):
        ctx["db_session"] = session_factory
        ctx["db_engine"] = engine
        ctx["llm_service"] = LLMService(LLMIntegrationConfig())
        ctx["prompt_manager"] = PromptManager(templates_dir="src/swarm/prompts")
        linkedin_config = get_linkedin_config()
        ctx["linkedin_client"] = LinkedinClient(
            client_id=linkedin_config.client_id,
            client_secret=linkedin_config.client_secret,
            redirect_uri=linkedin_config.redirect_uri
        )
        openclaw_config = get_openclaw_config()
        ctx["openclaw_client"] = OpenClawClient(
            webhook_url=openclaw_config.webhook_url,
            webhook_token=openclaw_config.webhook_token,
            telegram_chat_id=openclaw_config.telegram_chat_id
        )


async def on_shutdown(ctx):
    ctx["llm_service"].unload_model()
    await ctx["linkedin_client"].close()
    await ctx["openclaw_client"].close()
    await ctx["db_engine"].dispose()

class WorkerSettings():
    config = get_config()

    redis_settings: RedisSettings = RedisSettings(
        host=config.redis_host,
        port=config.redis_port,
        password=config.redis_password
    )

    functions = [content_generation, linkedin_publishing]
    max_jobs: int = 10
    job_timeout: int = 300
    on_startup = on_startup
    on_shutdown = on_shutdown

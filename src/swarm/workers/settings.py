import asyncio
import logging

from arq import cron
from arq.connections import RedisSettings

from swarm.database.config import get_config
from swarm.database.session import engine, session_factory
from swarm.integrations.linkedin.client import LinkedinClient
from swarm.integrations.linkedin.config import get_linkedin_config
from swarm.integrations.llm.config import LangSmithConfig, LLMIntegrationConfig
from swarm.integrations.llm.factory import make_llm_service
from swarm.integrations.llm.langsmith_observability import init_langsmith
from swarm.integrations.qdrant.client import QdrantService
from swarm.integrations.qdrant.config import get_qdrant_config
from swarm.integrations.qdrant.ingestion import DocumentIngester
from swarm.knowledge import KnowledgeLoader
from swarm.memory import RedisStore
from swarm.memory.config import get_redis_store_config
from swarm.prompts.context_builder import ContextBuilder
from swarm.workers.tasks.check_schedules import check_schedules
from swarm.workers.tasks.content_generation import content_generation
from swarm.workers.tasks.linkedin_publishing import linkedin_publishing
from swarm.workers.tasks.notifications import push_notification


async def on_startup(ctx):
    init_langsmith(LangSmithConfig())
    ctx["db_session"] = session_factory
    ctx["db_engine"] = engine
    llm_config = LLMIntegrationConfig()
    ctx["llm_config"] = llm_config
    ctx["llm_service"] = make_llm_service(llm_config)
    linkedin_config = get_linkedin_config()
    ctx["linkedin_client"] = LinkedinClient(
        client_id=linkedin_config.client_id,
        client_secret=linkedin_config.client_secret,
        redirect_uri=linkedin_config.redirect_uri,
    )
    redis_store = RedisStore(get_redis_store_config())
    await redis_store.connect()
    ctx["redis_store"] = redis_store

    knowledge_loader = KnowledgeLoader(knowledge_dir="src/swarm/knowledge")
    ctx["knowledge_loader"] = knowledge_loader
    ctx["context_builder"] = ContextBuilder(knowledge_loader, templates_dir="src/swarm/prompts")

    for domain in knowledge_loader.list_domains():
        cached = await redis_store.get_knowledge(domain)
        if cached is None:
            content = knowledge_loader.load_domain(domain)
            await redis_store.set_knowledge(domain, content)
            logging.info("Cached knowledge for domain '%s' in Redis", domain)
        else:
            logging.info("Knowledge for domain '%s' already cached in Redis", domain)

    qdrant_config = get_qdrant_config()
    try:
        qdrant_service = QdrantService(qdrant_config)
        await asyncio.to_thread(qdrant_service.health_check)
    except Exception as exc:
        logging.warning("Qdrant unavailable at worker startup: %s; running without RAG ingestion", exc)
        qdrant_service = None
    ctx["qdrant_service"] = qdrant_service

    if qdrant_service is not None:
        ingester = DocumentIngester(qdrant_service, knowledge_loader)
        for domain in knowledge_loader.list_domains():
            stored = await redis_store.get_knowledge_checksum(domain)
            try:
                n_chunks, checksum = await asyncio.to_thread(ingester.ingest_domain_if_changed, domain, stored)
            except Exception as exc:
                logging.warning("Qdrant ingest failed for domain '%s': %s; continuing", domain, exc)
                continue
            if n_chunks > 0:
                await redis_store.set_knowledge_checksum(domain, checksum)
                logging.info("Re-ingested %d chunks for domain '%s'", n_chunks, domain)


async def on_shutdown(ctx):
    ctx["llm_service"].unload_model()
    await ctx["linkedin_client"].close()
    await ctx["redis_store"].close()
    if ctx.get("qdrant_service") is not None:
        ctx["qdrant_service"].close()
    await ctx["db_engine"].dispose()


class WorkerSettings:
    config = get_config()

    redis_settings: RedisSettings = RedisSettings(
        host=config.redis_host, port=config.redis_port, password=config.redis_password
    )

    functions = [content_generation, linkedin_publishing, push_notification]
    cron_jobs = [cron(check_schedules, minute=set(range(60)))]
    max_jobs: int = 10
    job_timeout: int = 300
    on_startup = on_startup
    on_shutdown = on_shutdown


if __name__ == "__main__":
    from arq import run_worker

    asyncio.set_event_loop(asyncio.new_event_loop())
    run_worker(WorkerSettings)

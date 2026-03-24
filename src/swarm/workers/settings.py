from arq.connections import RedisSettings
from swarm.database.config import get_config
from swarm.workers.tasks.content_generation import content_generation
from swarm.workers.tasks.linkedin_publishing import linkedin_publishing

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

from swarm.workers.settings import WorkerSettings
from arq.worker import create_worker
import asyncio
import logging

def worker() -> None:
    """Start the ARQ background worker."""
    logging.basicConfig(level=logging.INFO)

    async def _run() -> None:
        w = create_worker(WorkerSettings)
        await w.async_run()

    asyncio.run(_run())

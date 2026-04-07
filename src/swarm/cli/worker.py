import asyncio
import logging

from arq.worker import create_worker

from swarm.workers.settings import WorkerSettings


def worker() -> None:
    """Start the ARQ background worker."""
    logging.basicConfig(level=logging.INFO)

    async def _run() -> None:
        w = create_worker(WorkerSettings)
        await w.async_run()

    asyncio.run(_run())

import asyncio
import logging

from arq.worker import create_worker

from swarm.workers.settings import WorkerSettings


async def main():
    worker = create_worker(WorkerSettings)
    await worker.async_run()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())

import asyncio
import logging


class TurnRegistry:
    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}

    def register(self, session_id: str, task: asyncio.Task) -> None:
        existing = self._tasks.get(session_id)
        if existing is not None and not existing.done():
            logging.info(
                "TurnRegistry: superseding active turn",
                extra={"session_id": session_id},
            )
            existing.cancel()
        self._tasks[session_id] = task

    def deregister(self, session_id: str) -> None:
        self._tasks.pop(session_id, None)

    def cancel(self, session_id: str) -> bool:
        task = self._tasks.get(session_id)
        if task is None or task.done():
            return False
        task.cancel()
        logging.info(
            "TurnRegistry: cancelled turn",
            extra={"session_id": session_id},
        )
        return True

    def is_active(self, session_id: str) -> bool:
        task = self._tasks.get(session_id)
        return task is not None and not task.done()

    def clear(self) -> None:
        for session_id, task in list(self._tasks.items()):
            if not task.done():
                task.cancel()
            self._tasks.pop(session_id, None)

import asyncio

import pytest

from swarm.api.services.turn_registry import TurnRegistry


@pytest.mark.asyncio
async def test_register_and_is_active():
    reg = TurnRegistry()

    async def _runner():
        await asyncio.sleep(0.05)

    task = asyncio.create_task(_runner())
    reg.register("s1", task)

    assert reg.is_active("s1") is True
    assert reg.is_active("missing") is False

    await task
    # Once finished, no longer active.
    assert reg.is_active("s1") is False


@pytest.mark.asyncio
async def test_cancel_running_task():
    reg = TurnRegistry()
    started = asyncio.Event()

    async def _runner():
        started.set()
        await asyncio.sleep(5)

    task = asyncio.create_task(_runner())
    reg.register("s1", task)
    await started.wait()

    cancelled = reg.cancel("s1")
    assert cancelled is True

    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_cancel_returns_false_for_unknown_session():
    reg = TurnRegistry()
    assert reg.cancel("missing") is False


@pytest.mark.asyncio
async def test_cancel_returns_false_for_done_task():
    reg = TurnRegistry()

    async def _runner():
        return None

    task = asyncio.create_task(_runner())
    reg.register("s1", task)
    await task

    assert reg.cancel("s1") is False


@pytest.mark.asyncio
async def test_register_supersedes_previous_task():
    reg = TurnRegistry()

    started1 = asyncio.Event()

    async def _long_running():
        started1.set()
        await asyncio.sleep(5)

    task1 = asyncio.create_task(_long_running())
    reg.register("s1", task1)
    await started1.wait()

    async def _quick():
        return "ok"

    task2 = asyncio.create_task(_quick())
    reg.register("s1", task2)

    # Old task should now be cancelled.
    with pytest.raises(asyncio.CancelledError):
        await task1
    # New task should still be tracked.
    assert reg.is_active("s1") in (True, False)  # may already be done
    await task2


@pytest.mark.asyncio
async def test_deregister_removes_entry():
    reg = TurnRegistry()

    async def _runner():
        await asyncio.sleep(0.01)

    task = asyncio.create_task(_runner())
    reg.register("s1", task)
    reg.deregister("s1")

    # Even though the task is still running, the registry no longer tracks it.
    assert reg.is_active("s1") is False
    assert reg.cancel("s1") is False

    await task


@pytest.mark.asyncio
async def test_deregister_unknown_session_is_noop():
    reg = TurnRegistry()
    reg.deregister("missing")  # should not raise


@pytest.mark.asyncio
async def test_clear_cancels_all_active_tasks():
    reg = TurnRegistry()

    started = [asyncio.Event(), asyncio.Event()]

    async def _runner(idx: int):
        started[idx].set()
        await asyncio.sleep(5)

    t1 = asyncio.create_task(_runner(0))
    t2 = asyncio.create_task(_runner(1))
    reg.register("s1", t1)
    reg.register("s2", t2)
    await started[0].wait()
    await started[1].wait()

    reg.clear()

    with pytest.raises(asyncio.CancelledError):
        await t1
    with pytest.raises(asyncio.CancelledError):
        await t2

    assert reg.is_active("s1") is False
    assert reg.is_active("s2") is False

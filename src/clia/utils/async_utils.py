"""
Async helper functions.

This module provides utilities for working with async code.
"""

from __future__ import annotations

import asyncio
import functools
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Awaitable, Callable, TypeVar

__all__ = [
    "run_sync",
    "run_async",
    "gather_with_errors",
    "timeout_after",
    "debounce",
]

T = TypeVar("T")

# Shared thread pool for sync operations
_thread_pool = ThreadPoolExecutor(max_workers=4)


async def run_sync(fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Run a synchronous function in a thread pool.

    Args:
        fn: Synchronous function.
        *args: Function arguments.
        **kwargs: Function keyword arguments.

    Returns:
        Function result.

    Example:
        >>> result = await run_sync(blocking_function, arg1, arg2)
    """
    loop = asyncio.get_running_loop()
    func = functools.partial(fn, *args, **kwargs)
    return await loop.run_in_executor(_thread_pool, func)


def run_async(coro: Awaitable[T]) -> T:
    """Run an async function synchronously.

    Warning: Don't use this if you're already in an async context.

    Args:
        coro: Coroutine to run.

    Returns:
        Coroutine result.
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is None:
        return asyncio.run(coro)
    else:
        # Already in async context, create a new loop in a thread
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result()


async def gather_with_errors(
    *coros: Awaitable[T],
    return_exceptions: bool = True,
) -> list[T | BaseException]:
    """Gather coroutines, collecting errors.

    Args:
        *coros: Coroutines to gather.
        return_exceptions: Whether to return exceptions in results.

    Returns:
        List of results or exceptions.
    """
    return await asyncio.gather(*coros, return_exceptions=return_exceptions)


async def timeout_after(
    coro: Awaitable[T],
    seconds: float,
    default: T | None = None,
) -> T | None:
    """Run coroutine with timeout, returning default on timeout.

    Args:
        coro: Coroutine to run.
        seconds: Timeout in seconds.
        default: Default value on timeout.

    Returns:
        Result or default.
    """
    try:
        return await asyncio.wait_for(coro, timeout=seconds)
    except asyncio.TimeoutError:
        return default


def debounce(
    wait: float,
) -> Callable[[Callable[..., Awaitable[T]]], Callable[..., Awaitable[T | None]]]:
    """Debounce decorator for async functions.

    Args:
        wait: Wait time in seconds.

    Returns:
        Decorator function.

    Example:
        >>> @debounce(0.5)
        ... async def save_data():
        ...     await db.save()
    """

    def decorator(
        fn: Callable[..., Awaitable[T]],
    ) -> Callable[..., Awaitable[T | None]]:
        last_call: float = 0
        pending_task: asyncio.Task[T] | None = None

        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> T | None:
            nonlocal last_call, pending_task

            import time

            now = time.time()

            if pending_task is not None:
                pending_task.cancel()

            async def delayed_call() -> T:
                await asyncio.sleep(wait)
                return await fn(*args, **kwargs)

            pending_task = asyncio.create_task(delayed_call())
            last_call = now

            try:
                return await pending_task
            except asyncio.CancelledError:
                return None

        return wrapper

    return decorator

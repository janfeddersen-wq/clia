"""
Timeout patterns for process execution.

This module provides timeout utilities for subprocess management.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator, Callable, Awaitable, TypeVar

__all__ = ["TimeoutHandler", "TimeoutConfig", "with_timeout"]

T = TypeVar("T")


@dataclass
class TimeoutConfig:
    """Configuration for timeout behavior.

    Attributes:
        total: Total timeout in seconds.
        idle: Idle timeout (no output) in seconds.
        graceful_shutdown: Time for graceful shutdown before kill.
    """

    total: int = 300  # 5 minutes
    idle: int = 60  # 1 minute
    graceful_shutdown: int = 5  # 5 seconds


class TimeoutHandler:
    """Handles timeout logic for processes.

    Provides utilities for managing process timeouts with
    both total and idle timeout support.

    Example:
        >>> handler = TimeoutHandler(config)
        >>> async with handler.timeout_context():
        ...     await long_running_operation()
    """

    def __init__(self, config: TimeoutConfig | None = None) -> None:
        """Initialize the handler.

        Args:
            config: Timeout configuration.
        """
        self._config = config or TimeoutConfig()

    @property
    def config(self) -> TimeoutConfig:
        """Get timeout configuration."""
        return self._config

    @asynccontextmanager
    async def timeout_context(
        self,
        total: int | None = None,
    ) -> AsyncIterator[None]:
        """Create a timeout context.

        Args:
            total: Override total timeout.

        Yields:
            None.

        Raises:
            asyncio.TimeoutError: If timeout is exceeded.
        """
        timeout = total or self._config.total

        try:
            async with asyncio.timeout(timeout):
                yield
        except asyncio.TimeoutError:
            raise asyncio.TimeoutError(f"Operation timed out after {timeout}s")

    async def run_with_idle_timeout(
        self,
        coro: Awaitable[T],
        idle_timeout: int | None = None,
    ) -> T:
        """Run a coroutine with idle timeout.

        Args:
            coro: Coroutine to run.
            idle_timeout: Idle timeout in seconds.

        Returns:
            Coroutine result.

        Raises:
            asyncio.TimeoutError: If idle timeout is exceeded.
        """
        timeout = idle_timeout or self._config.idle
        return await asyncio.wait_for(coro, timeout=timeout)

    async def run_with_heartbeat(
        self,
        coro: Awaitable[T],
        heartbeat: Callable[[], Awaitable[None]],
        interval: int = 10,
    ) -> T:
        """Run a coroutine with periodic heartbeat.

        Args:
            coro: Coroutine to run.
            heartbeat: Heartbeat callback.
            interval: Heartbeat interval in seconds.

        Returns:
            Coroutine result.
        """
        async def heartbeat_loop() -> None:
            while True:
                await asyncio.sleep(interval)
                await heartbeat()

        heartbeat_task = asyncio.create_task(heartbeat_loop())

        try:
            result = await coro
            return result
        finally:
            heartbeat_task.cancel()
            try:
                await heartbeat_task
            except asyncio.CancelledError:
                pass


async def with_timeout(
    coro: Awaitable[T],
    timeout: int,
    message: str = "Operation timed out",
) -> T:
    """Run a coroutine with timeout.

    Args:
        coro: Coroutine to run.
        timeout: Timeout in seconds.
        message: Timeout error message.

    Returns:
        Coroutine result.

    Raises:
        asyncio.TimeoutError: If timeout is exceeded.
    """
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except asyncio.TimeoutError:
        raise asyncio.TimeoutError(message)

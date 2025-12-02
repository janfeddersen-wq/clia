"""
Graceful shutdown handling.

This module provides utilities for coordinating graceful shutdown
across multiple components. It ensures:

- Components are shut down in the correct order
- Timeouts prevent hanging on unresponsive components
- Errors are collected and reported
- Resources are properly cleaned up

Example:
    >>> shutdown = GracefulShutdown()
    >>> await shutdown.shutdown_component("database", db.close)
    >>> await shutdown.shutdown_component("server", server.stop)
"""

from __future__ import annotations

import asyncio
import logging
import signal
from dataclasses import dataclass, field
from typing import Awaitable, Callable

__all__ = [
    "GracefulShutdown",
    "ShutdownCoordinator",
    "ShutdownError",
    "ShutdownResult",
]

logger = logging.getLogger(__name__)


class ShutdownError(Exception):
    """Error during shutdown.

    Attributes:
        component: Name of the component that failed.
        original_error: The original exception.
    """

    def __init__(self, component: str, original_error: Exception) -> None:
        """Initialize shutdown error.

        Args:
            component: Component name.
            original_error: Original exception.
        """
        super().__init__(f"Error shutting down {component}: {original_error}")
        self.component = component
        self.original_error = original_error


@dataclass
class ShutdownResult:
    """Result of a shutdown operation.

    Attributes:
        component: Name of the component.
        success: Whether shutdown was successful.
        duration: Time taken to shut down.
        error: Error if shutdown failed.
    """

    component: str
    success: bool
    duration: float
    error: Exception | None = None


class GracefulShutdown:
    """Handles graceful shutdown of components.

    Provides utilities for shutting down components with timeouts
    and error handling.

    Attributes:
        default_timeout: Default timeout for component shutdown.
        results: List of shutdown results.

    Example:
        >>> shutdown = GracefulShutdown(default_timeout=5.0)
        >>> await shutdown.shutdown_component("db", db.close)
        >>> if shutdown.all_successful:
        ...     print("Clean shutdown")
    """

    def __init__(self, default_timeout: float = 5.0) -> None:
        """Initialize graceful shutdown handler.

        Args:
            default_timeout: Default timeout in seconds.
        """
        self._default_timeout = default_timeout
        self._results: list[ShutdownResult] = []

    @property
    def default_timeout(self) -> float:
        """Get default timeout."""
        return self._default_timeout

    @property
    def results(self) -> list[ShutdownResult]:
        """Get shutdown results."""
        return self._results.copy()

    @property
    def all_successful(self) -> bool:
        """Check if all shutdowns were successful."""
        return all(r.success for r in self._results)

    @property
    def failed_components(self) -> list[str]:
        """Get list of failed component names."""
        return [r.component for r in self._results if not r.success]

    async def shutdown_component(
        self,
        name: str,
        shutdown_fn: Callable[[], Awaitable[None]],
        timeout: float | None = None,
    ) -> ShutdownResult:
        """Shut down a single component.

        Args:
            name: Component name.
            shutdown_fn: Async shutdown function.
            timeout: Timeout in seconds (uses default if None).

        Returns:
            ShutdownResult with success status and timing.
        """
        timeout = timeout if timeout is not None else self._default_timeout

        logger.info(f"Shutting down {name}...")
        start_time = asyncio.get_event_loop().time()

        try:
            await asyncio.wait_for(shutdown_fn(), timeout=timeout)
            duration = asyncio.get_event_loop().time() - start_time
            result = ShutdownResult(
                component=name,
                success=True,
                duration=duration,
            )
            logger.info(f"Shut down {name} in {duration:.2f}s")

        except asyncio.TimeoutError:
            duration = asyncio.get_event_loop().time() - start_time
            error = TimeoutError(f"Shutdown timed out after {timeout}s")
            result = ShutdownResult(
                component=name,
                success=False,
                duration=duration,
                error=error,
            )
            logger.warning(f"Shutdown of {name} timed out after {timeout}s")

        except Exception as e:
            duration = asyncio.get_event_loop().time() - start_time
            result = ShutdownResult(
                component=name,
                success=False,
                duration=duration,
                error=e,
            )
            logger.exception(f"Error shutting down {name}: {e}")

        self._results.append(result)
        return result

    async def shutdown_all(
        self,
        components: list[tuple[str, Callable[[], Awaitable[None]]]],
        parallel: bool = False,
    ) -> list[ShutdownResult]:
        """Shut down multiple components.

        Args:
            components: List of (name, shutdown_fn) tuples.
            parallel: Whether to shut down in parallel.

        Returns:
            List of shutdown results.
        """
        if parallel:
            tasks = [
                self.shutdown_component(name, fn) for name, fn in components
            ]
            return await asyncio.gather(*tasks)

        results = []
        for name, fn in components:
            result = await self.shutdown_component(name, fn)
            results.append(result)
        return results

    def reset(self) -> None:
        """Reset results for reuse."""
        self._results.clear()


@dataclass
class _ComponentInfo:
    """Information about a registered component."""

    name: str
    shutdown_fn: Callable[[], Awaitable[None]]
    priority: int = 0  # Lower = earlier shutdown
    timeout: float = 5.0


class ShutdownCoordinator:
    """Coordinates shutdown across multiple components.

    Components register their shutdown handlers and the coordinator
    ensures they are called in the correct order when shutdown is triggered.

    Attributes:
        is_shutting_down: Whether shutdown is in progress.

    Example:
        >>> coordinator = ShutdownCoordinator()
        >>> coordinator.register("database", db.close, priority=10)
        >>> coordinator.register("server", server.stop, priority=0)
        >>> await coordinator.shutdown()  # server stops first, then database
    """

    def __init__(self) -> None:
        """Initialize shutdown coordinator."""
        self._components: list[_ComponentInfo] = []
        self._shutdown_event = asyncio.Event()
        self._is_shutting_down = False
        self._graceful_shutdown = GracefulShutdown()

    @property
    def is_shutting_down(self) -> bool:
        """Check if shutdown is in progress."""
        return self._is_shutting_down

    def register(
        self,
        name: str,
        shutdown_fn: Callable[[], Awaitable[None]],
        priority: int = 0,
        timeout: float = 5.0,
    ) -> None:
        """Register a component for shutdown.

        Args:
            name: Component name.
            shutdown_fn: Async shutdown function.
            priority: Shutdown priority (lower = earlier).
            timeout: Shutdown timeout in seconds.
        """
        self._components.append(
            _ComponentInfo(
                name=name,
                shutdown_fn=shutdown_fn,
                priority=priority,
                timeout=timeout,
            )
        )

    def unregister(self, name: str) -> None:
        """Unregister a component.

        Args:
            name: Component name.
        """
        self._components = [c for c in self._components if c.name != name]

    async def shutdown(self) -> list[ShutdownResult]:
        """Trigger shutdown of all registered components.

        Components are shut down in priority order (lower first).

        Returns:
            List of shutdown results.
        """
        if self._is_shutting_down:
            logger.warning("Shutdown already in progress")
            return []

        self._is_shutting_down = True
        self._shutdown_event.set()

        # Sort by priority (lower first)
        sorted_components = sorted(self._components, key=lambda c: c.priority)

        results = []
        for component in sorted_components:
            result = await self._graceful_shutdown.shutdown_component(
                component.name,
                component.shutdown_fn,
                component.timeout,
            )
            results.append(result)

        return results

    async def wait_for_shutdown(self) -> None:
        """Wait until shutdown is triggered."""
        await self._shutdown_event.wait()

    def install_signal_handlers(self) -> None:
        """Install signal handlers for graceful shutdown."""
        loop = asyncio.get_running_loop()

        def signal_handler(sig: signal.Signals) -> None:
            logger.info(f"Received signal {sig.name}, initiating shutdown")
            asyncio.create_task(self.shutdown())

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda s=sig: signal_handler(s))

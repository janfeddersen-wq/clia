"""
Core infrastructure for CLIA.

This module provides foundational infrastructure components that are used
throughout the application:

- Event system for decoupled component communication
- Async queues with backpressure handling
- Rate limiting for API requests
- Graceful shutdown coordination

All components are designed to be async-first and follow the principle
of explicit dependency injection.
"""

from __future__ import annotations

__all__ = [
    "Event",
    "EventBus",
    "BoundedQueue",
    "RateLimiter",
    "GracefulShutdown",
]


def __getattr__(name: str) -> object:
    """Lazy import of core components."""
    if name == "Event":
        from clia.core.events import Event

        return Event
    if name == "EventBus":
        from clia.core.event_bus import EventBus

        return EventBus
    if name == "BoundedQueue":
        from clia.core.queues import BoundedQueue

        return BoundedQueue
    if name == "RateLimiter":
        from clia.core.rate_limiter import RateLimiter

        return RateLimiter
    if name == "GracefulShutdown":
        from clia.core.shutdown import GracefulShutdown

        return GracefulShutdown
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

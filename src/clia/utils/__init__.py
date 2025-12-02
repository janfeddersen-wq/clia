"""
Shared utilities for CLIA.

This module provides common utilities used across the application:

- async_utils: Async helper functions
- serialization: JSON/message serialization
- logging: Structured logging setup

"""

from __future__ import annotations

__all__ = [
    "run_sync",
    "serialize_message",
    "setup_logging",
]


def __getattr__(name: str) -> object:
    """Lazy import of utilities."""
    if name == "run_sync":
        from clia.utils.async_utils import run_sync

        return run_sync
    if name == "serialize_message":
        from clia.utils.serialization import serialize_message

        return serialize_message
    if name == "setup_logging":
        from clia.utils.logging import setup_logging

        return setup_logging
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

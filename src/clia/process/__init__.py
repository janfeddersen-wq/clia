"""
Subprocess management for CLIA.

This module provides utilities for subprocess execution:

- Executor: Async subprocess execution
- PTY: PTY handling with pexpect
- Timeout: Timeout patterns
- Terminator: Graceful process termination

Example:
    >>> executor = ProcessExecutor()
    >>> result = await executor.run("ls -la")
"""

from __future__ import annotations

__all__ = [
    "ProcessExecutor",
    "PtyHandler",
    "TimeoutHandler",
    "ProcessTerminator",
]


def __getattr__(name: str) -> object:
    """Lazy import of process components."""
    if name == "ProcessExecutor":
        from clia.process.executor import ProcessExecutor

        return ProcessExecutor
    if name == "PtyHandler":
        from clia.process.pty import PtyHandler

        return PtyHandler
    if name == "TimeoutHandler":
        from clia.process.timeout import TimeoutHandler

        return TimeoutHandler
    if name == "ProcessTerminator":
        from clia.process.terminator import ProcessTerminator

        return ProcessTerminator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

"""
Background workers for async processing.

This module provides worker classes for background task processing:

- LLMWorker: Processes LLM requests
- ToolWorker: Executes tool calls

Workers run as background tasks and communicate via queues.
"""

from __future__ import annotations

__all__ = [
    "LLMWorker",
    "ToolWorker",
]


def __getattr__(name: str) -> object:
    """Lazy import of workers."""
    if name == "LLMWorker":
        from clia.agents.workers.llm_worker import LLMWorker

        return LLMWorker
    if name == "ToolWorker":
        from clia.agents.workers.tool_worker import ToolWorker

        return ToolWorker
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

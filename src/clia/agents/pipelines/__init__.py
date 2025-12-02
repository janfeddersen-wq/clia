"""
Agent pipelines for structured workflows.

This module provides pipeline classes for complex multi-agent workflows:

- BasePipeline: Base class for pipelines
- CodingPipeline: Task → Tests → Code → Review workflow
- ReviewPipeline: Review loop pattern

Pipelines coordinate multiple agents to accomplish complex tasks
in a structured way.
"""

from __future__ import annotations

__all__ = [
    "BasePipeline",
    "CodingPipeline",
    "ReviewPipeline",
]


def __getattr__(name: str) -> object:
    """Lazy import of pipeline components."""
    if name == "BasePipeline":
        from clia.agents.pipelines.base import BasePipeline

        return BasePipeline
    if name == "CodingPipeline":
        from clia.agents.pipelines.coding import CodingPipeline

        return CodingPipeline
    if name == "ReviewPipeline":
        from clia.agents.pipelines.review import ReviewPipeline

        return ReviewPipeline
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

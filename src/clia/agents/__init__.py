"""
Agent system for CLIA.

This module provides the multi-agent orchestration system:

- BaseAgent: Wrapper around PydanticAI agents
- AgentFactory: Creates agents from configuration
- AgentOrchestrator: Coordinates multiple agents
- Pipelines: Task-specific agent workflows
- Workers: Background workers for async processing

Example:
    >>> orchestrator = AgentOrchestrator(config, event_bus, tools, store)
    >>> response = await orchestrator.process_message("Help me refactor this code")
"""

from __future__ import annotations

__all__ = [
    "BaseAgent",
    "AgentFactory",
    "AgentOrchestrator",
]


def __getattr__(name: str) -> object:
    """Lazy import of agent components."""
    if name == "BaseAgent":
        from clia.agents.base import BaseAgent

        return BaseAgent
    if name == "AgentFactory":
        from clia.agents.factory import AgentFactory

        return AgentFactory
    if name == "AgentOrchestrator":
        from clia.agents.orchestrator import AgentOrchestrator

        return AgentOrchestrator
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

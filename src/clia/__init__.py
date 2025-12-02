"""
CLIA - CLI Coding Assistant.

An enterprise-grade, fully async CLI Coding Assistant with multi-agent
orchestration, human-in-the-loop approval, extended thinking support,
and a plugin-based tool system.

Features:
    - Multi-agent orchestration powered by PydanticAI
    - Plugin-based tool system with auto-discovery
    - Human-in-the-loop approval with YOLO mode
    - Extended thinking extraction and display
    - Persistent SQLite-backed conversations
    - Hot-reload configuration
    - Rich terminal UI with prompt-toolkit
    - Multi-provider LLM support (OpenAI, Anthropic, Ollama, Google)

Example:
    >>> from clia import CliaApp
    >>> app = CliaApp()
    >>> await app.run()
"""

from __future__ import annotations

__version__ = "0.1.0"
__author__ = "Your Name"
__email__ = "your.email@example.com"

# Lazy imports to avoid circular dependencies and speed up startup
__all__ = [
    "__version__",
    "CliaApp",
    "Config",
    "EventBus",
]


def __getattr__(name: str) -> object:
    """Lazy import of main classes."""
    if name == "CliaApp":
        from clia.app import CliaApp

        return CliaApp
    if name == "Config":
        from clia.config.models import Config

        return Config
    if name == "EventBus":
        from clia.core.event_bus import EventBus

        return EventBus
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

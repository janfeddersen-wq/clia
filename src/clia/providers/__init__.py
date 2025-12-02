"""
LLM provider implementations.

This module provides implementations for multiple LLM providers:

- Anthropic (Claude)
- OpenAI (GPT)
- Ollama (Local models)
- Google (Gemini)

Each provider implements a common protocol for unified access.

Example:
    >>> from clia.providers.factory import ProviderFactory
    >>> provider = ProviderFactory.create(config)
    >>> response = await provider.complete(messages)
"""

from __future__ import annotations

__all__ = [
    "BaseProvider",
    "ProviderFactory",
    "AnthropicProvider",
    "OpenAIProvider",
    "OllamaProvider",
    "GoogleProvider",
    "FallbackProvider",
]


def __getattr__(name: str) -> object:
    """Lazy import of providers."""
    if name == "BaseProvider":
        from clia.providers.base import BaseProvider

        return BaseProvider
    if name == "ProviderFactory":
        from clia.providers.factory import ProviderFactory

        return ProviderFactory
    if name == "AnthropicProvider":
        from clia.providers.anthropic import AnthropicProvider

        return AnthropicProvider
    if name == "OpenAIProvider":
        from clia.providers.openai import OpenAIProvider

        return OpenAIProvider
    if name == "OllamaProvider":
        from clia.providers.ollama import OllamaProvider

        return OllamaProvider
    if name == "GoogleProvider":
        from clia.providers.google import GoogleProvider

        return GoogleProvider
    if name == "FallbackProvider":
        from clia.providers.fallback import FallbackProvider

        return FallbackProvider
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

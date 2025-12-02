"""
Fallback provider wrapper.

This module provides a fallback provider that tries multiple providers
in sequence.
"""

from __future__ import annotations

import logging
from typing import Any, AsyncIterator

from clia.providers.base import (
    BaseProvider,
    CompletionResponse,
    Message,
    ProviderError,
    StreamChunk,
)

__all__ = ["FallbackProvider"]

logger = logging.getLogger(__name__)


class FallbackProvider(BaseProvider):
    """Provider with fallback chain.

    Tries providers in order until one succeeds.

    Example:
        >>> providers = [AnthropicProvider(...), OpenAIProvider(...)]
        >>> fallback = FallbackProvider(providers)
        >>> response = await fallback.complete(messages)
    """

    def __init__(self, providers: list[BaseProvider]) -> None:
        """Initialize the fallback provider.

        Args:
            providers: List of providers in priority order.

        Raises:
            ValueError: If no providers are given.
        """
        if not providers:
            raise ValueError("At least one provider is required")

        self._providers = providers
        self._current_index = 0

    @property
    def name(self) -> str:
        """Get provider name."""
        return f"fallback({self._providers[self._current_index].name})"

    @property
    def model(self) -> str:
        """Get model identifier."""
        return self._providers[self._current_index].model

    @property
    def current_provider(self) -> BaseProvider:
        """Get the current active provider."""
        return self._providers[self._current_index]

    @property
    def providers(self) -> list[BaseProvider]:
        """Get all providers."""
        return self._providers.copy()

    async def complete(
        self,
        messages: list[Message],
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
    ) -> CompletionResponse:
        """Complete with fallback.

        Tries each provider in order until one succeeds.

        Args:
            messages: Conversation messages.
            system: System prompt.
            temperature: Sampling temperature.
            max_tokens: Maximum response tokens.
            tools: Tool definitions.

        Returns:
            CompletionResponse.

        Raises:
            ProviderError: If all providers fail.
        """
        last_error: Exception | None = None

        for i, provider in enumerate(self._providers):
            try:
                self._current_index = i
                response = await provider.complete(
                    messages=messages,
                    system=system,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    tools=tools,
                )
                return response

            except Exception as e:
                logger.warning(f"Provider {provider.name} failed: {e}")
                last_error = e
                continue

        raise ProviderError(
            f"All providers failed. Last error: {last_error}",
            provider="fallback",
            retryable=False,
        )

    async def stream(
        self,
        messages: list[Message],
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[StreamChunk]:
        """Stream with fallback.

        Tries each provider in order until one succeeds.

        Args:
            messages: Conversation messages.
            system: System prompt.
            temperature: Sampling temperature.
            max_tokens: Maximum response tokens.
            tools: Tool definitions.

        Yields:
            StreamChunk objects.

        Raises:
            ProviderError: If all providers fail.
        """
        last_error: Exception | None = None

        for i, provider in enumerate(self._providers):
            try:
                self._current_index = i
                async for chunk in provider.stream(
                    messages=messages,
                    system=system,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    tools=tools,
                ):
                    yield chunk
                return

            except Exception as e:
                logger.warning(f"Provider {provider.name} failed: {e}")
                last_error = e
                continue

        raise ProviderError(
            f"All providers failed. Last error: {last_error}",
            provider="fallback",
            retryable=False,
        )

    async def check_health(self) -> bool:
        """Check if any provider is healthy.

        Returns:
            True if at least one provider is healthy.
        """
        for provider in self._providers:
            if await provider.check_health():
                return True
        return False

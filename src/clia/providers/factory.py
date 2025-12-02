"""
Provider factory.

This module provides the ProviderFactory for creating provider instances.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clia.config.models import ProviderConfig
    from clia.providers.base import BaseProvider

__all__ = ["ProviderFactory"]


class ProviderFactory:
    """Factory for creating LLM providers.

    Creates appropriate provider instances based on configuration.

    Example:
        >>> provider = ProviderFactory.create(config)
        >>> response = await provider.complete(messages)
    """

    @staticmethod
    def create(config: ProviderConfig) -> BaseProvider:
        """Create a provider from configuration.

        Args:
            config: Provider configuration.

        Returns:
            Configured provider instance.

        Raises:
            ValueError: If provider name is unknown.
        """
        if config.name == "anthropic":
            from clia.providers.anthropic import AnthropicProvider

            return AnthropicProvider(config)

        elif config.name == "openai":
            from clia.providers.openai import OpenAIProvider

            return OpenAIProvider(config)

        elif config.name == "ollama":
            from clia.providers.ollama import OllamaProvider

            return OllamaProvider(config)

        elif config.name == "google":
            from clia.providers.google import GoogleProvider

            return GoogleProvider(config)

        else:
            raise ValueError(f"Unknown provider: {config.name}")

    @staticmethod
    def create_with_fallbacks(
        primary: ProviderConfig,
        fallbacks: list[ProviderConfig],
    ) -> BaseProvider:
        """Create a provider with fallback chain.

        Args:
            primary: Primary provider configuration.
            fallbacks: Fallback provider configurations.

        Returns:
            FallbackProvider wrapping all providers.
        """
        from clia.providers.fallback import FallbackProvider

        providers = [ProviderFactory.create(primary)]
        for fallback in fallbacks:
            providers.append(ProviderFactory.create(fallback))

        return FallbackProvider(providers)

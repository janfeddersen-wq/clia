"""
Anthropic provider implementation.

This module provides the Anthropic (Claude) provider.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, AsyncIterator

from clia.providers.base import (
    BaseProvider,
    CompletionResponse,
    Message,
    ProviderError,
    StreamChunk,
)

if TYPE_CHECKING:
    from clia.config.models import ProviderConfig

__all__ = ["AnthropicProvider"]

logger = logging.getLogger(__name__)


class AnthropicProvider(BaseProvider):
    """Anthropic Claude provider.

    Provides access to Claude models via the Anthropic API.

    Example:
        >>> provider = AnthropicProvider(config)
        >>> response = await provider.complete(messages)
    """

    def __init__(self, config: ProviderConfig) -> None:
        """Initialize the provider.

        Args:
            config: Provider configuration.
        """
        self._config = config
        self._client: Any = None

    @property
    def name(self) -> str:
        """Get provider name."""
        return "anthropic"

    @property
    def model(self) -> str:
        """Get model identifier."""
        return self._config.model

    def _get_client(self) -> Any:
        """Get or create the Anthropic client."""
        if self._client is None:
            try:
                import anthropic

                api_key = (
                    self._config.api_key.get_secret_value()
                    if self._config.api_key
                    else None
                )

                self._client = anthropic.AsyncAnthropic(
                    api_key=api_key,
                    base_url=self._config.base_url,
                    timeout=self._config.timeout,
                    max_retries=self._config.max_retries,
                )
            except ImportError:
                raise ProviderError(
                    "anthropic package not installed. Install with: pip install anthropic",
                    provider=self.name,
                )

        return self._client

    async def complete(
        self,
        messages: list[Message],
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
    ) -> CompletionResponse:
        """Complete a conversation.

        Args:
            messages: Conversation messages.
            system: System prompt.
            temperature: Sampling temperature.
            max_tokens: Maximum response tokens.
            tools: Tool definitions.

        Returns:
            CompletionResponse.
        """
        client = self._get_client()

        # Convert messages
        anthropic_messages = [
            {"role": m.role, "content": m.content}
            for m in messages
        ]

        kwargs: dict[str, Any] = {
            "model": self._config.model,
            "messages": anthropic_messages,
            "max_tokens": max_tokens or self._config.max_tokens,
        }

        if system:
            kwargs["system"] = system
        if temperature is not None:
            kwargs["temperature"] = temperature
        if tools:
            kwargs["tools"] = tools

        try:
            response = await client.messages.create(**kwargs)

            content = ""
            thinking = None
            tool_calls: list[dict[str, Any]] = []

            for block in response.content:
                if hasattr(block, "text"):
                    content += block.text
                elif hasattr(block, "thinking"):
                    thinking = block.thinking
                elif block.type == "tool_use":
                    tool_calls.append({
                        "id": block.id,
                        "name": block.name,
                        "input": block.input,
                    })

            return CompletionResponse(
                content=content,
                thinking=thinking,
                finish_reason=response.stop_reason or "stop",
                usage={
                    "prompt_tokens": response.usage.input_tokens,
                    "completion_tokens": response.usage.output_tokens,
                },
                model=response.model,
                tool_calls=tool_calls,
            )

        except Exception as e:
            raise ProviderError(
                str(e),
                provider=self.name,
                retryable=True,
            ) from e

    async def stream(
        self,
        messages: list[Message],
        system: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        tools: list[dict[str, Any]] | None = None,
    ) -> AsyncIterator[StreamChunk]:
        """Stream a completion.

        Args:
            messages: Conversation messages.
            system: System prompt.
            temperature: Sampling temperature.
            max_tokens: Maximum response tokens.
            tools: Tool definitions.

        Yields:
            StreamChunk objects.
        """
        client = self._get_client()

        # Convert messages
        anthropic_messages = [
            {"role": m.role, "content": m.content}
            for m in messages
        ]

        kwargs: dict[str, Any] = {
            "model": self._config.model,
            "messages": anthropic_messages,
            "max_tokens": max_tokens or self._config.max_tokens,
        }

        if system:
            kwargs["system"] = system
        if temperature is not None:
            kwargs["temperature"] = temperature
        if tools:
            kwargs["tools"] = tools

        try:
            async with client.messages.stream(**kwargs) as stream:
                async for event in stream:
                    if hasattr(event, "delta") and hasattr(event.delta, "text"):
                        yield StreamChunk(
                            content=event.delta.text,
                            is_thinking=False,
                        )

            yield StreamChunk(
                content="",
                is_final=True,
                finish_reason="stop",
            )

        except Exception as e:
            raise ProviderError(
                str(e),
                provider=self.name,
                retryable=True,
            ) from e

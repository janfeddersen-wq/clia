"""
OpenAI provider implementation.

This module provides the OpenAI (GPT) provider.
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

__all__ = ["OpenAIProvider"]

logger = logging.getLogger(__name__)


class OpenAIProvider(BaseProvider):
    """OpenAI GPT provider.

    Provides access to GPT models via the OpenAI API.

    Example:
        >>> provider = OpenAIProvider(config)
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
        return "openai"

    @property
    def model(self) -> str:
        """Get model identifier."""
        return self._config.model

    def _get_client(self) -> Any:
        """Get or create the OpenAI client."""
        if self._client is None:
            try:
                import openai

                api_key = (
                    self._config.api_key.get_secret_value()
                    if self._config.api_key
                    else None
                )

                self._client = openai.AsyncOpenAI(
                    api_key=api_key,
                    base_url=self._config.base_url,
                    timeout=self._config.timeout,
                    max_retries=self._config.max_retries,
                )
            except ImportError:
                raise ProviderError(
                    "openai package not installed. Install with: pip install openai",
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

        # Build messages list
        openai_messages: list[dict[str, Any]] = []

        if system:
            openai_messages.append({"role": "system", "content": system})

        for m in messages:
            openai_messages.append({"role": m.role, "content": m.content})

        kwargs: dict[str, Any] = {
            "model": self._config.model,
            "messages": openai_messages,
        }

        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        if temperature is not None:
            kwargs["temperature"] = temperature
        if tools:
            kwargs["tools"] = tools

        try:
            response = await client.chat.completions.create(**kwargs)

            choice = response.choices[0]
            content = choice.message.content or ""

            usage = {}
            if response.usage:
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                }

            return CompletionResponse(
                content=content,
                finish_reason=choice.finish_reason or "stop",
                usage=usage,
                model=response.model,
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

        # Build messages list
        openai_messages: list[dict[str, Any]] = []

        if system:
            openai_messages.append({"role": "system", "content": system})

        for m in messages:
            openai_messages.append({"role": m.role, "content": m.content})

        kwargs: dict[str, Any] = {
            "model": self._config.model,
            "messages": openai_messages,
            "stream": True,
        }

        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        if temperature is not None:
            kwargs["temperature"] = temperature
        if tools:
            kwargs["tools"] = tools

        try:
            stream = await client.chat.completions.create(**kwargs)

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield StreamChunk(
                        content=chunk.choices[0].delta.content,
                    )

                if chunk.choices and chunk.choices[0].finish_reason:
                    yield StreamChunk(
                        content="",
                        is_final=True,
                        finish_reason=chunk.choices[0].finish_reason,
                    )

        except Exception as e:
            raise ProviderError(
                str(e),
                provider=self.name,
                retryable=True,
            ) from e

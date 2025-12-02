"""
Ollama provider implementation.

This module provides the Ollama provider for local models.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, AsyncIterator

import httpx

from clia.providers.base import (
    BaseProvider,
    CompletionResponse,
    Message,
    ProviderError,
    StreamChunk,
)

if TYPE_CHECKING:
    from clia.config.models import ProviderConfig

__all__ = ["OllamaProvider"]

logger = logging.getLogger(__name__)


class OllamaProvider(BaseProvider):
    """Ollama provider for local models.

    Provides access to locally-hosted models via Ollama.

    Example:
        >>> provider = OllamaProvider(config)
        >>> response = await provider.complete(messages)
    """

    def __init__(self, config: ProviderConfig) -> None:
        """Initialize the provider.

        Args:
            config: Provider configuration.
        """
        self._config = config
        self._base_url = config.base_url or "http://localhost:11434"
        self._client: httpx.AsyncClient | None = None

    @property
    def name(self) -> str:
        """Get provider name."""
        return "ollama"

    @property
    def model(self) -> str:
        """Get model identifier."""
        return self._config.model

    def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self._base_url,
                timeout=self._config.timeout,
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
            tools: Tool definitions (not supported by Ollama).

        Returns:
            CompletionResponse.
        """
        client = self._get_client()

        # Build messages list
        ollama_messages: list[dict[str, Any]] = []

        if system:
            ollama_messages.append({"role": "system", "content": system})

        for m in messages:
            ollama_messages.append({"role": m.role, "content": m.content})

        payload: dict[str, Any] = {
            "model": self._config.model,
            "messages": ollama_messages,
            "stream": False,
        }

        options: dict[str, Any] = {}
        if temperature is not None:
            options["temperature"] = temperature
        if max_tokens is not None:
            options["num_predict"] = max_tokens

        if options:
            payload["options"] = options

        try:
            response = await client.post("/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()

            content = data.get("message", {}).get("content", "")

            return CompletionResponse(
                content=content,
                finish_reason="stop",
                usage={
                    "prompt_tokens": data.get("prompt_eval_count", 0),
                    "completion_tokens": data.get("eval_count", 0),
                },
                model=self._config.model,
            )

        except httpx.HTTPError as e:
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
            tools: Tool definitions (not supported).

        Yields:
            StreamChunk objects.
        """
        client = self._get_client()

        # Build messages list
        ollama_messages: list[dict[str, Any]] = []

        if system:
            ollama_messages.append({"role": "system", "content": system})

        for m in messages:
            ollama_messages.append({"role": m.role, "content": m.content})

        payload: dict[str, Any] = {
            "model": self._config.model,
            "messages": ollama_messages,
            "stream": True,
        }

        options: dict[str, Any] = {}
        if temperature is not None:
            options["temperature"] = temperature
        if max_tokens is not None:
            options["num_predict"] = max_tokens

        if options:
            payload["options"] = options

        try:
            async with client.stream("POST", "/api/chat", json=payload) as response:
                response.raise_for_status()

                import json

                async for line in response.aiter_lines():
                    if line:
                        data = json.loads(line)
                        content = data.get("message", {}).get("content", "")

                        if content:
                            yield StreamChunk(content=content)

                        if data.get("done", False):
                            yield StreamChunk(
                                content="",
                                is_final=True,
                                finish_reason="stop",
                            )

        except httpx.HTTPError as e:
            raise ProviderError(
                str(e),
                provider=self.name,
                retryable=True,
            ) from e

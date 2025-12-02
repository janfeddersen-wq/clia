"""
Google provider implementation.

This module provides the Google (Gemini) provider.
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

__all__ = ["GoogleProvider"]

logger = logging.getLogger(__name__)


class GoogleProvider(BaseProvider):
    """Google Gemini provider.

    Provides access to Gemini models via the Google AI API.

    Example:
        >>> provider = GoogleProvider(config)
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
        return "google"

    @property
    def model(self) -> str:
        """Get model identifier."""
        return self._config.model

    def _get_client(self) -> Any:
        """Get or create the Google AI client."""
        if self._client is None:
            try:
                import google.generativeai as genai

                api_key = (
                    self._config.api_key.get_secret_value()
                    if self._config.api_key
                    else None
                )

                genai.configure(api_key=api_key)
                self._client = genai.GenerativeModel(self._config.model)

            except ImportError:
                raise ProviderError(
                    "google-generativeai package not installed. "
                    "Install with: pip install google-generativeai",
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
        model = self._get_client()

        # Convert messages to Gemini format
        history: list[dict[str, Any]] = []
        current_message = ""

        for m in messages:
            if m.role == "user":
                current_message = m.content
            else:
                history.append({
                    "role": "user" if m.role == "user" else "model",
                    "parts": [m.content],
                })

        try:
            # Create generation config
            generation_config: dict[str, Any] = {}
            if temperature is not None:
                generation_config["temperature"] = temperature
            if max_tokens is not None:
                generation_config["max_output_tokens"] = max_tokens

            # Start chat if there's history
            if history:
                chat = model.start_chat(history=history)
                response = await chat.send_message_async(
                    current_message,
                    generation_config=generation_config if generation_config else None,
                )
            else:
                response = await model.generate_content_async(
                    current_message,
                    generation_config=generation_config if generation_config else None,
                )

            content = response.text

            return CompletionResponse(
                content=content,
                finish_reason="stop",
                model=self._config.model,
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
        model = self._get_client()

        # Get the last user message
        current_message = ""
        for m in messages:
            if m.role == "user":
                current_message = m.content

        try:
            generation_config: dict[str, Any] = {}
            if temperature is not None:
                generation_config["temperature"] = temperature
            if max_tokens is not None:
                generation_config["max_output_tokens"] = max_tokens

            response = await model.generate_content_async(
                current_message,
                generation_config=generation_config if generation_config else None,
                stream=True,
            )

            async for chunk in response:
                if chunk.text:
                    yield StreamChunk(content=chunk.text)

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

"""
Provider protocol/interface.

This module defines the base protocol that all LLM providers must implement.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncIterator

__all__ = [
    "BaseProvider",
    "Message",
    "CompletionResponse",
    "StreamChunk",
    "ProviderError",
]


class ProviderError(Exception):
    """Error from LLM provider.

    Attributes:
        provider: Provider name.
        status_code: HTTP status code (if applicable).
        retryable: Whether the error is retryable.
    """

    def __init__(
        self,
        message: str,
        provider: str = "",
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        """Initialize provider error.

        Args:
            message: Error message.
            provider: Provider name.
            status_code: HTTP status code.
            retryable: Whether retryable.
        """
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.retryable = retryable


@dataclass
class Message:
    """A message in a conversation.

    Attributes:
        role: Message role (user, assistant, system).
        content: Message content.
        name: Optional name for the message.
    """

    role: str
    content: str
    name: str | None = None


@dataclass
class CompletionResponse:
    """Response from a completion request.

    Attributes:
        content: Response content.
        thinking: Optional thinking content.
        finish_reason: Reason for completion.
        usage: Token usage statistics.
        model: Model used.
        tool_calls: List of tool calls requested by the model.
    """

    content: str
    thinking: str | None = None
    finish_reason: str = "stop"
    usage: dict[str, int] = field(default_factory=dict)
    model: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class StreamChunk:
    """A chunk from streaming completion.

    Attributes:
        content: Content chunk.
        is_thinking: Whether this is thinking content.
        is_final: Whether this is the final chunk.
        finish_reason: Finish reason (in final chunk).
    """

    content: str
    is_thinking: bool = False
    is_final: bool = False
    finish_reason: str | None = None


class BaseProvider(ABC):
    """Abstract base class for LLM providers.

    All providers must implement this interface for unified access.

    Attributes:
        name: Provider name.
        model: Model identifier.

    Example:
        >>> provider = AnthropicProvider(config)
        >>> response = await provider.complete(messages)
        >>> async for chunk in provider.stream(messages):
        ...     print(chunk.content, end="")
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Get provider name."""
        ...

    @property
    @abstractmethod
    def model(self) -> str:
        """Get model identifier."""
        ...

    @abstractmethod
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
        ...

    @abstractmethod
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
        ...

    async def check_health(self) -> bool:
        """Check if provider is healthy.

        Returns:
            True if provider is accessible.
        """
        try:
            await self.complete(
                [Message(role="user", content="ping")],
                max_tokens=1,
            )
            return True
        except Exception:
            return False

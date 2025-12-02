"""
Domain models for persistence.

This module defines the data models for persisted entities:

- Session: A named workspace/project
- Thread: A conversation within a session
- Message: An individual message with metadata
- Checkpoint: A snapshot of conversation state

All models are immutable dataclasses with validation.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, auto
from typing import Any

__all__ = [
    "Session",
    "Thread",
    "Message",
    "MessageRole",
    "Checkpoint",
    "ToolCall",
    "ToolResult",
]


def _utc_now() -> datetime:
    """Get current UTC timestamp."""
    return datetime.now(timezone.utc)


def _new_id() -> str:
    """Generate a new UUID."""
    return str(uuid.uuid4())


class MessageRole(Enum):
    """Message role in conversation."""

    USER = auto()
    ASSISTANT = auto()
    SYSTEM = auto()
    TOOL = auto()


@dataclass(frozen=True)
class Session:
    """A named workspace/project session.

    Sessions group related threads and provide a namespace for
    conversation history.

    Attributes:
        id: Unique session identifier.
        name: Human-readable session name.
        description: Optional description.
        created_at: Creation timestamp.
        updated_at: Last update timestamp.
        metadata: Additional metadata.

    Example:
        >>> session = Session(name="my-project")
        >>> print(session.id)
    """

    name: str
    id: str = field(default_factory=_new_id)
    description: str = ""
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    metadata: dict[str, Any] = field(default_factory=dict)

    def with_update(self, **kwargs: Any) -> Session:
        """Create a copy with updated fields.

        Args:
            **kwargs: Fields to update.

        Returns:
            New Session with updates.
        """
        data = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "created_at": self.created_at,
            "updated_at": _utc_now(),
            "metadata": self.metadata.copy(),
        }
        data.update(kwargs)
        return Session(**data)


@dataclass(frozen=True)
class Thread:
    """A conversation thread within a session.

    Threads contain a sequence of messages and represent a single
    conversation flow.

    Attributes:
        id: Unique thread identifier.
        session_id: Parent session ID.
        title: Optional thread title.
        created_at: Creation timestamp.
        updated_at: Last update timestamp.
        message_count: Number of messages.
        metadata: Additional metadata.

    Example:
        >>> thread = Thread(session_id="abc-123")
        >>> print(thread.id)
    """

    session_id: str
    id: str = field(default_factory=_new_id)
    title: str = ""
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    message_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def with_update(self, **kwargs: Any) -> Thread:
        """Create a copy with updated fields.

        Args:
            **kwargs: Fields to update.

        Returns:
            New Thread with updates.
        """
        data = {
            "id": self.id,
            "session_id": self.session_id,
            "title": self.title,
            "created_at": self.created_at,
            "updated_at": _utc_now(),
            "message_count": self.message_count,
            "metadata": self.metadata.copy(),
        }
        data.update(kwargs)
        return Thread(**data)


@dataclass(frozen=True)
class ToolCall:
    """A tool call made by the assistant.

    Attributes:
        id: Unique tool call identifier.
        name: Tool name.
        arguments: Tool arguments.
    """

    name: str
    arguments: dict[str, Any]
    id: str = field(default_factory=_new_id)


@dataclass(frozen=True)
class ToolResult:
    """Result of a tool call.

    Attributes:
        tool_call_id: ID of the tool call.
        content: Result content.
        success: Whether execution succeeded.
        error: Error message if failed.
    """

    tool_call_id: str
    content: Any
    success: bool = True
    error: str | None = None


@dataclass(frozen=True)
class Message:
    """An individual message in a thread.

    Messages represent user inputs, assistant responses, and tool
    interactions.

    Attributes:
        id: Unique message identifier.
        thread_id: Parent thread ID.
        role: Message role (user, assistant, system, tool).
        content: Message content.
        created_at: Creation timestamp.
        thinking: Optional thinking content.
        tool_calls: List of tool calls (for assistant messages).
        tool_result: Tool result (for tool messages).
        usage: Token usage statistics.
        metadata: Additional metadata.

    Example:
        >>> msg = Message(
        ...     thread_id="thread-123",
        ...     role=MessageRole.USER,
        ...     content="Hello!"
        ... )
    """

    thread_id: str
    role: MessageRole
    content: str
    id: str = field(default_factory=_new_id)
    created_at: datetime = field(default_factory=_utc_now)
    thinking: str | None = None
    tool_calls: tuple[ToolCall, ...] = field(default_factory=tuple)
    tool_result: ToolResult | None = None
    usage: dict[str, int] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_user(self) -> bool:
        """Check if this is a user message."""
        return self.role == MessageRole.USER

    @property
    def is_assistant(self) -> bool:
        """Check if this is an assistant message."""
        return self.role == MessageRole.ASSISTANT

    @property
    def is_system(self) -> bool:
        """Check if this is a system message."""
        return self.role == MessageRole.SYSTEM

    @property
    def is_tool(self) -> bool:
        """Check if this is a tool message."""
        return self.role == MessageRole.TOOL

    @property
    def has_tool_calls(self) -> bool:
        """Check if message has tool calls."""
        return len(self.tool_calls) > 0


@dataclass(frozen=True)
class Checkpoint:
    """A snapshot of conversation state.

    Checkpoints allow restoring conversation to a previous state
    and support branching.

    Attributes:
        id: Unique checkpoint identifier.
        thread_id: Parent thread ID.
        message_id: ID of the message at this checkpoint.
        created_at: Creation timestamp.
        description: Optional description.
        state: Serialized conversation state.
        metadata: Additional metadata.

    Example:
        >>> checkpoint = Checkpoint(
        ...     thread_id="thread-123",
        ...     message_id="msg-456",
        ...     description="Before refactoring"
        ... )
    """

    thread_id: str
    message_id: str
    id: str = field(default_factory=_new_id)
    created_at: datetime = field(default_factory=_utc_now)
    description: str = ""
    state: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

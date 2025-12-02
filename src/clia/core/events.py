"""
Event types and base event classes.

This module defines the event system used for decoupled communication
between components. Events are immutable data classes that carry
information about state changes or actions.

Event Hierarchy:
    - Event (base class)
        - SystemEvent (lifecycle events)
        - AgentEvent (agent-related events)
        - ToolEvent (tool execution events)
        - UIEvent (user interface events)

Example:
    >>> event = MessageEvent(content="Hello", role="user")
    >>> await event_bus.publish(event)
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, auto
from typing import Any

__all__ = [
    # Base
    "Event",
    "EventType",
    # System events
    "SystemEvent",
    "StartupEvent",
    "ShutdownEvent",
    "ConfigReloadEvent",
    # Agent events
    "AgentEvent",
    "MessageEvent",
    "ThinkingEvent",
    "ResponseEvent",
    "StreamChunkEvent",
    # Tool events
    "ToolEvent",
    "ToolRequestEvent",
    "ToolApprovalEvent",
    "ToolResultEvent",
    # UI events
    "UIEvent",
    "InputEvent",
    "OutputEvent",
    "PromptEvent",
]


class EventType(Enum):
    """Enumeration of event types for routing."""

    # System
    STARTUP = auto()
    SHUTDOWN = auto()
    CONFIG_RELOAD = auto()

    # Agent
    MESSAGE = auto()
    THINKING = auto()
    RESPONSE = auto()
    STREAM_CHUNK = auto()

    # Tool
    TOOL_REQUEST = auto()
    TOOL_APPROVAL = auto()
    TOOL_RESULT = auto()

    # UI
    INPUT = auto()
    OUTPUT = auto()
    PROMPT = auto()


@dataclass(frozen=True, slots=True)
class Event:
    """Base class for all events.

    Events are immutable and carry a unique ID and timestamp.
    Subclasses should define additional fields for their specific data.

    Attributes:
        id: Unique event identifier.
        timestamp: When the event was created.
        event_type: Type of the event for routing.
    """

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    event_type: EventType = field(default=EventType.MESSAGE)

    def __post_init__(self) -> None:
        """Validate event after initialization."""
        pass


# ============================================================================
# System Events
# ============================================================================


@dataclass(frozen=True, slots=True)
class SystemEvent(Event):
    """Base class for system lifecycle events."""

    pass


@dataclass(frozen=True, slots=True)
class StartupEvent(SystemEvent):
    """Emitted when the application starts."""

    event_type: EventType = field(default=EventType.STARTUP)


@dataclass(frozen=True, slots=True)
class ShutdownEvent(SystemEvent):
    """Emitted when the application is shutting down.

    Attributes:
        reason: Reason for shutdown (e.g., "user_request", "signal").
        graceful: Whether this is a graceful shutdown.
    """

    reason: str = "user_request"
    graceful: bool = True
    event_type: EventType = field(default=EventType.SHUTDOWN)


@dataclass(frozen=True, slots=True)
class ConfigReloadEvent(SystemEvent):
    """Emitted when configuration is reloaded.

    Attributes:
        changed_keys: List of configuration keys that changed.
    """

    changed_keys: tuple[str, ...] = field(default_factory=tuple)
    event_type: EventType = field(default=EventType.CONFIG_RELOAD)


# ============================================================================
# Agent Events
# ============================================================================


@dataclass(frozen=True, slots=True)
class AgentEvent(Event):
    """Base class for agent-related events.

    Attributes:
        session_id: Session identifier.
        thread_id: Thread identifier.
    """

    session_id: str = ""
    thread_id: str = ""


@dataclass(frozen=True, slots=True)
class MessageEvent(AgentEvent):
    """A message in the conversation.

    Attributes:
        content: Message content.
        role: Message role (user, assistant, system).
    """

    content: str = ""
    role: str = "user"
    event_type: EventType = field(default=EventType.MESSAGE)


@dataclass(frozen=True, slots=True)
class ThinkingEvent(AgentEvent):
    """Extended thinking content from the model.

    Attributes:
        thinking: The thinking content.
        is_complete: Whether thinking is complete.
    """

    thinking: str = ""
    is_complete: bool = False
    event_type: EventType = field(default=EventType.THINKING)


@dataclass(frozen=True, slots=True)
class ResponseEvent(AgentEvent):
    """A complete response from the agent.

    Attributes:
        content: Response content.
        thinking: Optional thinking that preceded the response.
        usage: Token usage statistics.
    """

    content: str = ""
    thinking: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    event_type: EventType = field(default=EventType.RESPONSE)


@dataclass(frozen=True, slots=True)
class StreamChunkEvent(AgentEvent):
    """A streaming chunk from the agent.

    Attributes:
        chunk: The text chunk.
        is_thinking: Whether this is thinking content.
        is_final: Whether this is the final chunk.
    """

    chunk: str = ""
    is_thinking: bool = False
    is_final: bool = False
    event_type: EventType = field(default=EventType.STREAM_CHUNK)


# ============================================================================
# Tool Events
# ============================================================================


@dataclass(frozen=True, slots=True)
class ToolEvent(Event):
    """Base class for tool-related events.

    Attributes:
        tool_name: Name of the tool.
        tool_call_id: Unique identifier for this tool call.
    """

    tool_name: str = ""
    tool_call_id: str = field(default_factory=lambda: str(uuid.uuid4()))


@dataclass(frozen=True, slots=True)
class ToolRequestEvent(ToolEvent):
    """Request to execute a tool.

    Attributes:
        arguments: Tool arguments.
        requires_approval: Whether this tool requires approval.
    """

    arguments: dict[str, Any] = field(default_factory=dict)
    requires_approval: bool = False
    event_type: EventType = field(default=EventType.TOOL_REQUEST)


@dataclass(frozen=True, slots=True)
class ToolApprovalEvent(ToolEvent):
    """Approval status for a tool request.

    Attributes:
        approved: Whether the tool was approved.
        reason: Reason for approval/rejection.
    """

    approved: bool = False
    reason: str = ""
    event_type: EventType = field(default=EventType.TOOL_APPROVAL)


@dataclass(frozen=True, slots=True)
class ToolResultEvent(ToolEvent):
    """Result of a tool execution.

    Attributes:
        result: The tool result.
        success: Whether execution was successful.
        error: Error message if execution failed.
        duration_ms: Execution duration in milliseconds.
    """

    result: Any = None
    success: bool = True
    error: str | None = None
    duration_ms: float = 0.0
    event_type: EventType = field(default=EventType.TOOL_RESULT)


# ============================================================================
# UI Events
# ============================================================================


@dataclass(frozen=True, slots=True)
class UIEvent(Event):
    """Base class for UI-related events."""

    pass


@dataclass(frozen=True, slots=True)
class InputEvent(UIEvent):
    """User input event.

    Attributes:
        text: The input text.
        is_command: Whether this is a slash command.
    """

    text: str = ""
    is_command: bool = False
    event_type: EventType = field(default=EventType.INPUT)


@dataclass(frozen=True, slots=True)
class OutputEvent(UIEvent):
    """Output to display.

    Attributes:
        content: Content to display.
        style: Output style (info, warning, error, code, etc.).
    """

    content: str = ""
    style: str = "default"
    event_type: EventType = field(default=EventType.OUTPUT)


@dataclass(frozen=True, slots=True)
class PromptEvent(UIEvent):
    """Prompt for user input.

    Attributes:
        message: Prompt message.
        choices: Optional list of choices.
        default: Default value.
    """

    message: str = ""
    choices: tuple[str, ...] = field(default_factory=tuple)
    default: str | None = None
    event_type: EventType = field(default=EventType.PROMPT)

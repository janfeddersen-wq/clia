"""
Tests for clia.core.events module.
"""

from __future__ import annotations

import pytest

from clia.core.events import (
    Event,
    EventType,
    MessageEvent,
    ThinkingEvent,
    ToolRequestEvent,
    ShutdownEvent,
)


class TestEvent:
    """Tests for Event base class."""

    def test_event_has_unique_id(self) -> None:
        """Test that each event has a unique ID."""
        event1 = Event()
        event2 = Event()
        assert event1.id != event2.id

    def test_event_has_timestamp(self) -> None:
        """Test that events have timestamps."""
        event = Event()
        assert event.timestamp is not None

    def test_event_is_frozen(self) -> None:
        """Test that events are immutable."""
        event = Event()
        with pytest.raises(AttributeError):
            event.id = "new-id"  # type: ignore


class TestMessageEvent:
    """Tests for MessageEvent."""

    def test_message_event_creation(self) -> None:
        """Test creating a message event."""
        event = MessageEvent(content="Hello", role="user")
        assert event.content == "Hello"
        assert event.role == "user"
        assert event.event_type == EventType.MESSAGE

    def test_message_event_with_session(self) -> None:
        """Test message event with session info."""
        event = MessageEvent(
            content="Test",
            role="assistant",
            session_id="sess-123",
            thread_id="thread-456",
        )
        assert event.session_id == "sess-123"
        assert event.thread_id == "thread-456"


class TestThinkingEvent:
    """Tests for ThinkingEvent."""

    def test_thinking_event_creation(self) -> None:
        """Test creating a thinking event."""
        event = ThinkingEvent(thinking="Let me think...")
        assert event.thinking == "Let me think..."
        assert event.event_type == EventType.THINKING

    def test_thinking_event_complete_flag(self) -> None:
        """Test thinking complete flag."""
        event = ThinkingEvent(thinking="Done", is_complete=True)
        assert event.is_complete is True


class TestToolRequestEvent:
    """Tests for ToolRequestEvent."""

    def test_tool_request_creation(self) -> None:
        """Test creating a tool request event."""
        event = ToolRequestEvent(
            tool_name="read_file",
            arguments={"path": "/tmp/test.txt"},
        )
        assert event.tool_name == "read_file"
        assert event.arguments == {"path": "/tmp/test.txt"}
        assert event.event_type == EventType.TOOL_REQUEST


class TestShutdownEvent:
    """Tests for ShutdownEvent."""

    def test_shutdown_event_creation(self) -> None:
        """Test creating a shutdown event."""
        event = ShutdownEvent(reason="user_request")
        assert event.reason == "user_request"
        assert event.graceful is True

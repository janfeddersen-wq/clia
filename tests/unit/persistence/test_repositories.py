"""
Tests for persistence repositories.
"""

from __future__ import annotations

import pytest


class TestSessionRepository:
    """Tests for SessionRepository."""

    @pytest.mark.asyncio
    async def test_create_session(self, store) -> None:
        """Test creating a session."""
        session = await store.create_session("test-session")
        assert session.name == "test-session"
        assert session.id is not None

    @pytest.mark.asyncio
    async def test_get_session(self, store) -> None:
        """Test getting a session."""
        created = await store.create_session("test")
        retrieved = await store.get_session(created.id)
        assert retrieved is not None
        assert retrieved.name == "test"

    @pytest.mark.asyncio
    async def test_get_session_by_name(self, store) -> None:
        """Test getting session by name."""
        await store.create_session("unique-name")
        session = await store.get_session_by_name("unique-name")
        assert session is not None


class TestThreadRepository:
    """Tests for ThreadRepository."""

    @pytest.mark.asyncio
    async def test_create_thread(self, store) -> None:
        """Test creating a thread."""
        session = await store.create_session("test")
        thread = await store.create_thread(session.id, title="Test Thread")
        assert thread.title == "Test Thread"
        assert thread.session_id == session.id


class TestMessageRepository:
    """Tests for MessageRepository."""

    @pytest.mark.asyncio
    async def test_add_message(self, store) -> None:
        """Test adding a message."""
        session = await store.create_session("test")
        thread = await store.create_thread(session.id)
        message = await store.add_message(thread.id, "Hello!", role="user")
        assert message.content == "Hello!"

    @pytest.mark.asyncio
    async def test_list_messages(self, store) -> None:
        """Test listing messages."""
        session = await store.create_session("test")
        thread = await store.create_thread(session.id)
        await store.add_message(thread.id, "First", role="user")
        await store.add_message(thread.id, "Second", role="assistant")

        messages = await store.list_messages(thread.id)
        assert len(messages) == 2

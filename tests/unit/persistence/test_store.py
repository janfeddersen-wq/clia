"""
Tests for clia.persistence.store module.
"""

from __future__ import annotations

import pytest


class TestConversationStore:
    """Tests for ConversationStore."""

    @pytest.mark.asyncio
    async def test_initialize(self, store) -> None:
        """Test store initialization."""
        assert store.is_initialized

    @pytest.mark.asyncio
    async def test_full_workflow(self, store) -> None:
        """Test complete session/thread/message workflow."""
        # Create session
        session = await store.create_session("test-project", "Test project")
        assert session.name == "test-project"

        # Create thread
        thread = await store.create_thread(session.id, "Initial thread")
        assert thread.session_id == session.id

        # Add messages
        msg1 = await store.add_message(thread.id, "Hello", role="user")
        msg2 = await store.add_message(thread.id, "Hi there!", role="assistant")

        # List messages
        messages = await store.list_messages(thread.id)
        assert len(messages) == 2

        # Create checkpoint
        checkpoint = await store.create_checkpoint(
            thread.id,
            msg1.id,
            "Before assistant response",
        )
        assert checkpoint.message_id == msg1.id

        # List checkpoints
        checkpoints = await store.list_checkpoints(thread.id)
        assert len(checkpoints) == 1

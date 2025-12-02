"""
High-level conversation store.

This module provides a high-level interface for conversation persistence,
abstracting over the repository layer.

Example:
    >>> store = ConversationStore(config)
    >>> await store.initialize()
    >>> session = await store.create_session("my-project")
    >>> thread = await store.create_thread(session.id)
    >>> await store.add_message(thread.id, "Hello!", role="user")
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from clia.config.models import PersistenceConfig
    from clia.persistence.database import Database
    from clia.persistence.models import Checkpoint, Message, Session, Thread

__all__ = ["ConversationStore"]

logger = logging.getLogger(__name__)


class ConversationStore:
    """High-level interface for conversation persistence.

    Provides methods for managing sessions, threads, messages, and
    checkpoints with automatic database initialization and cleanup.

    Attributes:
        is_initialized: Whether the store has been initialized.

    Example:
        >>> store = ConversationStore(config)
        >>> await store.initialize()
        >>> session = await store.create_session("project")
        >>> await store.close()
    """

    def __init__(self, config: PersistenceConfig) -> None:
        """Initialize the conversation store.

        Args:
            config: Persistence configuration.
        """
        self._config = config
        self._db: Database | None = None
        self._is_initialized = False

    @property
    def is_initialized(self) -> bool:
        """Check if store is initialized."""
        return self._is_initialized

    async def initialize(self) -> None:
        """Initialize the store and database.

        Creates the database file and runs migrations if needed.
        """
        from clia.persistence.database import Database

        self._db = Database(self._config)
        await self._db.initialize()
        self._is_initialized = True
        logger.info("Conversation store initialized")

    async def close(self) -> None:
        """Close the store and database connection."""
        if self._db is not None:
            await self._db.close()
            self._db = None
        self._is_initialized = False
        logger.info("Conversation store closed")

    # =========================================================================
    # Session operations
    # =========================================================================

    async def create_session(self, name: str, description: str = "") -> Session:
        """Create a new session.

        Args:
            name: Session name.
            description: Optional description.

        Returns:
            Created session.
        """
        from clia.persistence.repositories.sessions import SessionRepository

        repo = SessionRepository(self._db)
        return await repo.create(name=name, description=description)

    async def get_session(self, session_id: str) -> Session | None:
        """Get a session by ID.

        Args:
            session_id: Session ID.

        Returns:
            Session or None if not found.
        """
        from clia.persistence.repositories.sessions import SessionRepository

        repo = SessionRepository(self._db)
        return await repo.get(session_id)

    async def get_session_by_name(self, name: str) -> Session | None:
        """Get a session by name.

        Args:
            name: Session name.

        Returns:
            Session or None if not found.
        """
        from clia.persistence.repositories.sessions import SessionRepository

        repo = SessionRepository(self._db)
        return await repo.get_by_name(name)

    async def list_sessions(self) -> list[Session]:
        """List all sessions.

        Returns:
            List of sessions.
        """
        from clia.persistence.repositories.sessions import SessionRepository

        repo = SessionRepository(self._db)
        return await repo.list_all()

    async def delete_session(self, session_id: str) -> bool:
        """Delete a session and all its threads.

        Args:
            session_id: Session ID.

        Returns:
            True if deleted, False if not found.
        """
        from clia.persistence.repositories.sessions import SessionRepository

        repo = SessionRepository(self._db)
        return await repo.delete(session_id)

    # =========================================================================
    # Thread operations
    # =========================================================================

    async def create_thread(self, session_id: str, title: str = "") -> Thread:
        """Create a new thread in a session.

        Args:
            session_id: Parent session ID.
            title: Optional thread title.

        Returns:
            Created thread.
        """
        from clia.persistence.repositories.threads import ThreadRepository

        repo = ThreadRepository(self._db)
        return await repo.create(session_id=session_id, title=title)

    async def get_thread(self, thread_id: str) -> Thread | None:
        """Get a thread by ID.

        Args:
            thread_id: Thread ID.

        Returns:
            Thread or None if not found.
        """
        from clia.persistence.repositories.threads import ThreadRepository

        repo = ThreadRepository(self._db)
        return await repo.get(thread_id)

    async def list_threads(self, session_id: str) -> list[Thread]:
        """List all threads in a session.

        Args:
            session_id: Session ID.

        Returns:
            List of threads.
        """
        from clia.persistence.repositories.threads import ThreadRepository

        repo = ThreadRepository(self._db)
        return await repo.list_by_session(session_id)

    async def delete_thread(self, thread_id: str) -> bool:
        """Delete a thread and all its messages.

        Args:
            thread_id: Thread ID.

        Returns:
            True if deleted, False if not found.
        """
        from clia.persistence.repositories.threads import ThreadRepository

        repo = ThreadRepository(self._db)
        return await repo.delete(thread_id)

    # =========================================================================
    # Message operations
    # =========================================================================

    async def add_message(
        self,
        thread_id: str,
        content: str,
        role: str = "user",
        thinking: str | None = None,
    ) -> Message:
        """Add a message to a thread.

        Args:
            thread_id: Thread ID.
            content: Message content.
            role: Message role (user, assistant, system, tool).
            thinking: Optional thinking content.

        Returns:
            Created message.
        """
        from clia.persistence.repositories.messages import MessageRepository

        repo = MessageRepository(self._db)
        return await repo.create(
            thread_id=thread_id,
            content=content,
            role=role,
            thinking=thinking,
        )

    async def get_message(self, message_id: str) -> Message | None:
        """Get a message by ID.

        Args:
            message_id: Message ID.

        Returns:
            Message or None if not found.
        """
        from clia.persistence.repositories.messages import MessageRepository

        repo = MessageRepository(self._db)
        return await repo.get(message_id)

    async def list_messages(
        self,
        thread_id: str,
        limit: int | None = None,
        before_id: str | None = None,
    ) -> list[Message]:
        """List messages in a thread.

        Args:
            thread_id: Thread ID.
            limit: Maximum messages to return.
            before_id: Return messages before this ID.

        Returns:
            List of messages.
        """
        from clia.persistence.repositories.messages import MessageRepository

        repo = MessageRepository(self._db)
        return await repo.list_by_thread(thread_id, limit=limit, before_id=before_id)

    async def delete_message(self, message_id: str) -> bool:
        """Delete a message.

        Args:
            message_id: Message ID.

        Returns:
            True if deleted, False if not found.
        """
        from clia.persistence.repositories.messages import MessageRepository

        repo = MessageRepository(self._db)
        return await repo.delete(message_id)

    # =========================================================================
    # Checkpoint operations
    # =========================================================================

    async def create_checkpoint(
        self,
        thread_id: str,
        message_id: str,
        description: str = "",
    ) -> Checkpoint:
        """Create a checkpoint at a message.

        Args:
            thread_id: Thread ID.
            message_id: Message ID.
            description: Optional description.

        Returns:
            Created checkpoint.
        """
        from clia.persistence.repositories.checkpoints import CheckpointRepository

        repo = CheckpointRepository(self._db)
        return await repo.create(
            thread_id=thread_id,
            message_id=message_id,
            description=description,
        )

    async def get_checkpoint(self, checkpoint_id: str) -> Checkpoint | None:
        """Get a checkpoint by ID.

        Args:
            checkpoint_id: Checkpoint ID.

        Returns:
            Checkpoint or None if not found.
        """
        from clia.persistence.repositories.checkpoints import CheckpointRepository

        repo = CheckpointRepository(self._db)
        return await repo.get(checkpoint_id)

    async def list_checkpoints(self, thread_id: str) -> list[Checkpoint]:
        """List all checkpoints in a thread.

        Args:
            thread_id: Thread ID.

        Returns:
            List of checkpoints.
        """
        from clia.persistence.repositories.checkpoints import CheckpointRepository

        repo = CheckpointRepository(self._db)
        return await repo.list_by_thread(thread_id)

    async def restore_checkpoint(self, checkpoint_id: str) -> bool:
        """Restore a thread to a checkpoint.

        Deletes all messages after the checkpoint's message.

        Args:
            checkpoint_id: Checkpoint ID.

        Returns:
            True if restored, False if checkpoint not found.
        """
        from clia.persistence.repositories.checkpoints import CheckpointRepository

        repo = CheckpointRepository(self._db)
        return await repo.restore(checkpoint_id)

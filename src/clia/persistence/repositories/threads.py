"""
Thread repository.

This module provides data access for Thread entities.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from clia.persistence.models import Thread
from clia.persistence.repositories.base import BaseRepository

if TYPE_CHECKING:
    pass

__all__ = ["ThreadRepository"]

logger = logging.getLogger(__name__)


class ThreadRepository(BaseRepository[Thread]):
    """Repository for Thread entities.

    Provides CRUD operations for threads.

    Example:
        >>> repo = ThreadRepository(db)
        >>> thread = await repo.create(session_id="abc-123")
        >>> threads = await repo.list_by_session("abc-123")
    """

    table_name = "threads"

    async def create(
        self,
        session_id: str,
        title: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> Thread:
        """Create a new thread.

        Args:
            session_id: Parent session ID.
            title: Optional thread title.
            metadata: Optional metadata.

        Returns:
            Created thread.
        """
        thread = Thread(
            session_id=session_id,
            title=title,
            metadata=metadata or {},
        )

        async with self.db.transaction() as conn:
            await conn.execute(
                """
                INSERT INTO threads (id, session_id, title, created_at, updated_at, message_count, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    thread.id,
                    thread.session_id,
                    thread.title,
                    thread.created_at.isoformat(),
                    thread.updated_at.isoformat(),
                    thread.message_count,
                    json.dumps(thread.metadata),
                ),
            )

        logger.debug(f"Created thread: {thread.id}")
        return thread

    async def get(self, id: str) -> Thread | None:
        """Get a thread by ID.

        Args:
            id: Thread ID.

        Returns:
            Thread or None if not found.
        """
        row = await self.db.fetchone(
            "SELECT * FROM threads WHERE id = ?",
            (id,),
        )

        if row is None:
            return None

        return self._row_to_thread(row)

    async def list_by_session(self, session_id: str) -> list[Thread]:
        """List all threads in a session.

        Args:
            session_id: Session ID.

        Returns:
            List of threads ordered by updated_at desc.
        """
        rows = await self.db.fetchall(
            "SELECT * FROM threads WHERE session_id = ? ORDER BY updated_at DESC",
            (session_id,),
        )

        return [self._row_to_thread(row) for row in rows]

    async def update(
        self,
        id: str,
        title: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Thread | None:
        """Update a thread.

        Args:
            id: Thread ID.
            title: New title (optional).
            metadata: New metadata (optional).

        Returns:
            Updated thread or None if not found.
        """
        thread = await self.get(id)
        if thread is None:
            return None

        updates: dict[str, Any] = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        if title is not None:
            updates["title"] = title
        if metadata is not None:
            updates["metadata"] = json.dumps(metadata)

        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [id]

        async with self.db.transaction() as conn:
            await conn.execute(
                f"UPDATE threads SET {set_clause} WHERE id = ?",
                values,
            )

        return await self.get(id)

    async def increment_message_count(self, id: str) -> None:
        """Increment the message count for a thread.

        Args:
            id: Thread ID.
        """
        async with self.db.transaction() as conn:
            await conn.execute(
                """
                UPDATE threads
                SET message_count = message_count + 1,
                    updated_at = ?
                WHERE id = ?
                """,
                (datetime.now(timezone.utc).isoformat(), id),
            )

    async def delete(self, id: str) -> bool:
        """Delete a thread and all its messages.

        Args:
            id: Thread ID.

        Returns:
            True if deleted, False if not found.
        """
        if not await self.exists(id):
            return False

        async with self.db.transaction() as conn:
            # Delete messages
            await conn.execute(
                "DELETE FROM messages WHERE thread_id = ?",
                (id,),
            )
            # Delete checkpoints
            await conn.execute(
                "DELETE FROM checkpoints WHERE thread_id = ?",
                (id,),
            )
            # Delete thread
            await conn.execute(
                "DELETE FROM threads WHERE id = ?",
                (id,),
            )

        logger.debug(f"Deleted thread: {id}")
        return True

    def _row_to_thread(self, row: Any) -> Thread:
        """Convert a database row to a Thread.

        Args:
            row: Database row.

        Returns:
            Thread instance.
        """
        data = self._row_to_dict(row)
        return Thread(
            id=data["id"],
            session_id=data["session_id"],
            title=data.get("title", ""),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            message_count=data.get("message_count", 0),
            metadata=json.loads(data.get("metadata", "{}")),
        )

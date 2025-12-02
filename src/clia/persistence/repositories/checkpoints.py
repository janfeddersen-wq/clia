"""
Checkpoint repository.

This module provides data access for Checkpoint entities.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import TYPE_CHECKING, Any

from clia.persistence.models import Checkpoint
from clia.persistence.repositories.base import BaseRepository

if TYPE_CHECKING:
    pass

__all__ = ["CheckpointRepository"]

logger = logging.getLogger(__name__)


class CheckpointRepository(BaseRepository[Checkpoint]):
    """Repository for Checkpoint entities.

    Provides CRUD operations for checkpoints.

    Example:
        >>> repo = CheckpointRepository(db)
        >>> cp = await repo.create(thread_id="t-123", message_id="m-456")
        >>> checkpoints = await repo.list_by_thread("t-123")
    """

    table_name = "checkpoints"

    async def create(
        self,
        thread_id: str,
        message_id: str,
        description: str = "",
        state: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Checkpoint:
        """Create a new checkpoint.

        Args:
            thread_id: Thread ID.
            message_id: Message ID at this checkpoint.
            description: Optional description.
            state: Optional state snapshot.
            metadata: Optional metadata.

        Returns:
            Created checkpoint.
        """
        checkpoint = Checkpoint(
            thread_id=thread_id,
            message_id=message_id,
            description=description,
            state=state or {},
            metadata=metadata or {},
        )

        async with self.db.transaction() as conn:
            await conn.execute(
                """
                INSERT INTO checkpoints (
                    id, thread_id, message_id, created_at,
                    description, state, metadata
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    checkpoint.id,
                    checkpoint.thread_id,
                    checkpoint.message_id,
                    checkpoint.created_at.isoformat(),
                    checkpoint.description,
                    json.dumps(checkpoint.state),
                    json.dumps(checkpoint.metadata),
                ),
            )

        logger.debug(f"Created checkpoint: {checkpoint.id}")
        return checkpoint

    async def get(self, id: str) -> Checkpoint | None:
        """Get a checkpoint by ID.

        Args:
            id: Checkpoint ID.

        Returns:
            Checkpoint or None if not found.
        """
        row = await self.db.fetchone(
            "SELECT * FROM checkpoints WHERE id = ?",
            (id,),
        )

        if row is None:
            return None

        return self._row_to_checkpoint(row)

    async def list_by_thread(self, thread_id: str) -> list[Checkpoint]:
        """List all checkpoints in a thread.

        Args:
            thread_id: Thread ID.

        Returns:
            List of checkpoints ordered by created_at desc.
        """
        rows = await self.db.fetchall(
            "SELECT * FROM checkpoints WHERE thread_id = ? ORDER BY created_at DESC",
            (thread_id,),
        )

        return [self._row_to_checkpoint(row) for row in rows]

    async def delete(self, id: str) -> bool:
        """Delete a checkpoint.

        Args:
            id: Checkpoint ID.

        Returns:
            True if deleted, False if not found.
        """
        if not await self.exists(id):
            return False

        async with self.db.transaction() as conn:
            await conn.execute(
                "DELETE FROM checkpoints WHERE id = ?",
                (id,),
            )

        logger.debug(f"Deleted checkpoint: {id}")
        return True

    async def restore(self, id: str) -> bool:
        """Restore a thread to a checkpoint.

        Deletes all messages after the checkpoint's message.

        Args:
            id: Checkpoint ID.

        Returns:
            True if restored, False if checkpoint not found.
        """
        checkpoint = await self.get(id)
        if checkpoint is None:
            return False

        from clia.persistence.repositories.messages import MessageRepository

        message_repo = MessageRepository(self._db)
        deleted_count = await message_repo.delete_after(
            checkpoint.thread_id,
            checkpoint.message_id,
        )

        logger.info(
            f"Restored checkpoint {id}, deleted {deleted_count} messages"
        )
        return True

    def _row_to_checkpoint(self, row: Any) -> Checkpoint:
        """Convert a database row to a Checkpoint.

        Args:
            row: Database row.

        Returns:
            Checkpoint instance.
        """
        data = self._row_to_dict(row)
        return Checkpoint(
            id=data["id"],
            thread_id=data["thread_id"],
            message_id=data["message_id"],
            created_at=datetime.fromisoformat(data["created_at"]),
            description=data.get("description", ""),
            state=json.loads(data.get("state", "{}")),
            metadata=json.loads(data.get("metadata", "{}")),
        )

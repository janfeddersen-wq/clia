"""
Session repository.

This module provides data access for Session entities.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from clia.persistence.models import Session
from clia.persistence.repositories.base import BaseRepository

if TYPE_CHECKING:
    pass

__all__ = ["SessionRepository"]

logger = logging.getLogger(__name__)


class SessionRepository(BaseRepository[Session]):
    """Repository for Session entities.

    Provides CRUD operations for sessions.

    Example:
        >>> repo = SessionRepository(db)
        >>> session = await repo.create(name="my-project")
        >>> sessions = await repo.list_all()
    """

    table_name = "sessions"

    async def create(
        self,
        name: str,
        description: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> Session:
        """Create a new session.

        Args:
            name: Session name.
            description: Optional description.
            metadata: Optional metadata.

        Returns:
            Created session.
        """
        session = Session(
            name=name,
            description=description,
            metadata=metadata or {},
        )

        async with self.db.transaction() as conn:
            await conn.execute(
                """
                INSERT INTO sessions (id, name, description, created_at, updated_at, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session.id,
                    session.name,
                    session.description,
                    session.created_at.isoformat(),
                    session.updated_at.isoformat(),
                    json.dumps(session.metadata),
                ),
            )

        logger.debug(f"Created session: {session.id}")
        return session

    async def get(self, id: str) -> Session | None:
        """Get a session by ID.

        Args:
            id: Session ID.

        Returns:
            Session or None if not found.
        """
        row = await self.db.fetchone(
            "SELECT * FROM sessions WHERE id = ?",
            (id,),
        )

        if row is None:
            return None

        return self._row_to_session(row)

    async def get_by_name(self, name: str) -> Session | None:
        """Get a session by name.

        Args:
            name: Session name.

        Returns:
            Session or None if not found.
        """
        row = await self.db.fetchone(
            "SELECT * FROM sessions WHERE name = ?",
            (name,),
        )

        if row is None:
            return None

        return self._row_to_session(row)

    async def list_all(self) -> list[Session]:
        """List all sessions.

        Returns:
            List of sessions ordered by updated_at desc.
        """
        rows = await self.db.fetchall(
            "SELECT * FROM sessions ORDER BY updated_at DESC",
        )

        return [self._row_to_session(row) for row in rows]

    async def update(
        self,
        id: str,
        name: str | None = None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Session | None:
        """Update a session.

        Args:
            id: Session ID.
            name: New name (optional).
            description: New description (optional).
            metadata: New metadata (optional).

        Returns:
            Updated session or None if not found.
        """
        session = await self.get(id)
        if session is None:
            return None

        updates: dict[str, Any] = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        if name is not None:
            updates["name"] = name
        if description is not None:
            updates["description"] = description
        if metadata is not None:
            updates["metadata"] = json.dumps(metadata)

        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [id]

        async with self.db.transaction() as conn:
            await conn.execute(
                f"UPDATE sessions SET {set_clause} WHERE id = ?",
                values,
            )

        return await self.get(id)

    async def delete(self, id: str) -> bool:
        """Delete a session and all its threads.

        Args:
            id: Session ID.

        Returns:
            True if deleted, False if not found.
        """
        if not await self.exists(id):
            return False

        async with self.db.transaction() as conn:
            # Delete messages in all threads
            await conn.execute(
                """
                DELETE FROM messages WHERE thread_id IN (
                    SELECT id FROM threads WHERE session_id = ?
                )
                """,
                (id,),
            )
            # Delete threads
            await conn.execute(
                "DELETE FROM threads WHERE session_id = ?",
                (id,),
            )
            # Delete session
            await conn.execute(
                "DELETE FROM sessions WHERE id = ?",
                (id,),
            )

        logger.debug(f"Deleted session: {id}")
        return True

    def _row_to_session(self, row: Any) -> Session:
        """Convert a database row to a Session.

        Args:
            row: Database row.

        Returns:
            Session instance.
        """
        data = self._row_to_dict(row)
        return Session(
            id=data["id"],
            name=data["name"],
            description=data.get("description", ""),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            metadata=json.loads(data.get("metadata", "{}")),
        )

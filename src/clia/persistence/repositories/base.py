"""
Base repository class.

This module provides the abstract base class for all repositories,
defining common patterns and utilities.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, Generic, TypeVar

if TYPE_CHECKING:
    from clia.persistence.database import Database

__all__ = ["BaseRepository"]

logger = logging.getLogger(__name__)

T = TypeVar("T")  # Entity type


class BaseRepository(ABC, Generic[T]):
    """Abstract base class for repositories.

    Provides common patterns for CRUD operations and database access.

    Attributes:
        db: Database instance.
        table_name: Name of the database table.

    Example:
        >>> class UserRepository(BaseRepository[User]):
        ...     table_name = "users"
        ...     async def get(self, id: str) -> User | None:
        ...         ...
    """

    table_name: str = ""

    def __init__(self, db: Database | None) -> None:
        """Initialize the repository.

        Args:
            db: Database instance.
        """
        self._db = db

    @property
    def db(self) -> Database:
        """Get database instance.

        Raises:
            RuntimeError: If database is not set.
        """
        if self._db is None:
            raise RuntimeError("Repository database not initialized")
        return self._db

    @abstractmethod
    async def get(self, id: str) -> T | None:
        """Get an entity by ID.

        Args:
            id: Entity ID.

        Returns:
            Entity or None if not found.
        """
        ...

    @abstractmethod
    async def delete(self, id: str) -> bool:
        """Delete an entity by ID.

        Args:
            id: Entity ID.

        Returns:
            True if deleted, False if not found.
        """
        ...

    async def exists(self, id: str) -> bool:
        """Check if an entity exists.

        Args:
            id: Entity ID.

        Returns:
            True if exists.
        """
        result = await self.db.fetchone(
            f"SELECT 1 FROM {self.table_name} WHERE id = ?",
            (id,),
        )
        return result is not None

    async def count(self) -> int:
        """Count all entities.

        Returns:
            Entity count.
        """
        result = await self.db.fetchone(
            f"SELECT COUNT(*) FROM {self.table_name}",
        )
        return result[0] if result else 0

    def _row_to_dict(self, row: Any) -> dict[str, Any]:
        """Convert a database row to a dictionary.

        Args:
            row: Database row (typically aiosqlite.Row).

        Returns:
            Dictionary of column values.
        """
        if row is None:
            return {}
        if hasattr(row, "keys"):
            return {k: row[k] for k in row.keys()}
        return dict(row)

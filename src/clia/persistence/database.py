"""
Async SQLite connection manager.

This module provides an async SQLite database manager with:

- Connection pooling
- WAL mode for better concurrency
- Automatic migrations
- Transaction support
- Graceful shutdown

Example:
    >>> db = Database(Path("clia.db"))
    >>> await db.initialize()
    >>> async with db.connection() as conn:
    ...     await conn.execute("SELECT 1")
    >>> await db.close()
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any, AsyncIterator

import aiosqlite

if TYPE_CHECKING:
    from clia.config.models import PersistenceConfig

__all__ = [
    "Database",
    "DatabaseError",
]

logger = logging.getLogger(__name__)


class DatabaseError(Exception):
    """Database operation error.

    Attributes:
        operation: The operation that failed.
        original_error: The original exception.
    """

    def __init__(
        self,
        message: str,
        operation: str | None = None,
        original_error: Exception | None = None,
    ) -> None:
        """Initialize database error.

        Args:
            message: Error message.
            operation: Operation that failed.
            original_error: Original exception.
        """
        super().__init__(message)
        self.operation = operation
        self.original_error = original_error


class Database:
    """Async SQLite database manager.

    Provides connection pooling, WAL mode, and migration support
    for the SQLite database.

    Attributes:
        path: Path to the database file.
        is_initialized: Whether the database has been initialized.

    Example:
        >>> db = Database(Path("clia.db"))
        >>> await db.initialize()
        >>> async with db.connection() as conn:
        ...     result = await conn.execute("SELECT * FROM sessions")
    """

    def __init__(self, config: PersistenceConfig) -> None:
        """Initialize the database manager.

        Args:
            config: Persistence configuration.
        """
        self._config = config
        self._path = config.get_expanded_path()
        self._pool: asyncio.Queue[aiosqlite.Connection] = asyncio.Queue(
            maxsize=config.pool_size
        )
        self._is_initialized = False
        self._connection_count = 0

    @property
    def path(self) -> Path:
        """Get database path."""
        return self._path

    @property
    def is_initialized(self) -> bool:
        """Check if database is initialized."""
        return self._is_initialized

    async def initialize(self) -> None:
        """Initialize the database.

        Creates the database file if it doesn't exist, enables WAL mode,
        and runs pending migrations.

        Raises:
            DatabaseError: If initialization fails.
        """
        if self._is_initialized:
            return

        try:
            # Ensure parent directory exists
            self._path.parent.mkdir(parents=True, exist_ok=True)

            # Create initial connection to set up database
            async with aiosqlite.connect(self._path) as conn:
                # Enable WAL mode if configured
                if self._config.wal_mode:
                    await conn.execute("PRAGMA journal_mode=WAL")

                # Set other pragmas for performance
                await conn.execute("PRAGMA foreign_keys=ON")
                await conn.execute("PRAGMA synchronous=NORMAL")

                await conn.commit()

            # Run migrations
            await self._run_migrations()

            # Pre-populate connection pool
            for _ in range(self._config.pool_size):
                conn = await self._create_connection()
                await self._pool.put(conn)

            self._is_initialized = True
            logger.info(f"Database initialized at {self._path}")

        except Exception as e:
            raise DatabaseError(
                f"Failed to initialize database: {e}",
                operation="initialize",
                original_error=e,
            ) from e

    async def close(self) -> None:
        """Close all database connections.

        Drains the connection pool and closes all connections.
        """
        if not self._is_initialized:
            return

        # Close all pooled connections
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                await conn.close()
            except asyncio.QueueEmpty:
                break

        self._is_initialized = False
        logger.info("Database closed")

    @asynccontextmanager
    async def connection(self) -> AsyncIterator[aiosqlite.Connection]:
        """Get a connection from the pool.

        Yields:
            A database connection.

        Example:
            >>> async with db.connection() as conn:
            ...     await conn.execute("SELECT 1")
        """
        if not self._is_initialized:
            raise DatabaseError("Database not initialized")

        conn: aiosqlite.Connection | None = None
        try:
            conn = await self._pool.get()
            yield conn
        except asyncio.CancelledError:
            logger.warning("Database connection context cancelled")
            raise
        finally:
            if conn is not None:
                try:
                    await self._pool.put(conn)
                except asyncio.CancelledError:
                    # Still need to return connection even if cancelled
                    # Use shield to ensure the connection is returned
                    try:
                        await asyncio.shield(self._pool.put(conn))
                    except asyncio.CancelledError:
                        # If still cancelled, just put it back anyway
                        self._pool.put_nowait(conn)

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[aiosqlite.Connection]:
        """Get a connection with an active transaction.

        Automatically commits on success, rolls back on exception.

        Yields:
            A database connection with active transaction.

        Example:
            >>> async with db.transaction() as conn:
            ...     await conn.execute("INSERT INTO ...")
        """
        async with self.connection() as conn:
            try:
                yield conn
                await conn.commit()
            except Exception:
                await conn.rollback()
                raise

    async def execute(
        self,
        sql: str,
        parameters: tuple[Any, ...] | dict[str, Any] = (),
    ) -> aiosqlite.Cursor:
        """Execute a SQL statement.

        Args:
            sql: SQL statement.
            parameters: Query parameters.

        Returns:
            Cursor with results.
        """
        async with self.connection() as conn:
            return await conn.execute(sql, parameters)

    async def executemany(
        self,
        sql: str,
        parameters: list[tuple[Any, ...]],
    ) -> aiosqlite.Cursor:
        """Execute a SQL statement with multiple parameter sets.

        Args:
            sql: SQL statement.
            parameters: List of parameter tuples.

        Returns:
            Cursor.
        """
        async with self.connection() as conn:
            return await conn.executemany(sql, parameters)

    async def fetchone(
        self,
        sql: str,
        parameters: tuple[Any, ...] | dict[str, Any] = (),
    ) -> tuple[Any, ...] | None:
        """Execute and fetch one row.

        Args:
            sql: SQL statement.
            parameters: Query parameters.

        Returns:
            Row tuple or None.
        """
        async with self.connection() as conn:
            cursor = await conn.execute(sql, parameters)
            return await cursor.fetchone()

    async def fetchall(
        self,
        sql: str,
        parameters: tuple[Any, ...] | dict[str, Any] = (),
    ) -> list[tuple[Any, ...]]:
        """Execute and fetch all rows.

        Args:
            sql: SQL statement.
            parameters: Query parameters.

        Returns:
            List of row tuples.
        """
        async with self.connection() as conn:
            cursor = await conn.execute(sql, parameters)
            return await cursor.fetchall()

    async def _create_connection(self) -> aiosqlite.Connection:
        """Create a new database connection.

        Returns:
            New connection.
        """
        conn = await aiosqlite.connect(self._path)
        conn.row_factory = aiosqlite.Row
        await conn.execute("PRAGMA foreign_keys=ON")
        self._connection_count += 1
        return conn

    async def _run_migrations(self) -> None:
        """Run pending database migrations."""
        from clia.persistence.migrations import get_pending_migrations, run_migration

        async with aiosqlite.connect(self._path) as conn:
            # Create migrations table if needed
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS _migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            await conn.commit()

            # Get current version
            cursor = await conn.execute(
                "SELECT COALESCE(MAX(version), 0) FROM _migrations"
            )
            row = await cursor.fetchone()
            current_version = row[0] if row else 0

            # Run pending migrations
            for migration in get_pending_migrations(current_version):
                logger.info(f"Running migration: {migration.name}")
                await run_migration(conn, migration)
                await conn.execute(
                    "INSERT INTO _migrations (version, name) VALUES (?, ?)",
                    (migration.version, migration.name),
                )
                await conn.commit()

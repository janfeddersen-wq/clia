"""
Database migrations.

This module provides the migration infrastructure for schema changes.
Migrations are versioned and applied in order.

Example:
    >>> from clia.persistence.migrations import get_pending_migrations
    >>> for migration in get_pending_migrations(current_version=0):
    ...     await run_migration(conn, migration)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Callable, Awaitable

if TYPE_CHECKING:
    import aiosqlite

__all__ = [
    "Migration",
    "get_pending_migrations",
    "run_migration",
]


@dataclass
class Migration:
    """Represents a database migration.

    Attributes:
        version: Migration version number.
        name: Migration name.
        up: Forward migration function.
        down: Rollback migration function (optional).
    """

    version: int
    name: str
    up: Callable[["aiosqlite.Connection"], Awaitable[None]]
    down: Callable[["aiosqlite.Connection"], Awaitable[None]] | None = None


# Registry of all migrations
_MIGRATIONS: list[Migration] = []


def register_migration(
    version: int,
    name: str,
) -> Callable[
    [Callable[["aiosqlite.Connection"], Awaitable[None]]],
    Callable[["aiosqlite.Connection"], Awaitable[None]],
]:
    """Decorator to register a migration.

    Args:
        version: Migration version.
        name: Migration name.

    Returns:
        Decorator function.
    """

    def decorator(
        fn: Callable[["aiosqlite.Connection"], Awaitable[None]],
    ) -> Callable[["aiosqlite.Connection"], Awaitable[None]]:
        _MIGRATIONS.append(Migration(version=version, name=name, up=fn))
        return fn

    return decorator


def get_pending_migrations(current_version: int) -> list[Migration]:
    """Get all migrations after the current version.

    Args:
        current_version: Current database version.

    Returns:
        List of pending migrations sorted by version.
    """
    # Import to register migrations
    from clia.persistence.migrations import v001_initial  # noqa: F401

    pending = [m for m in _MIGRATIONS if m.version > current_version]
    return sorted(pending, key=lambda m: m.version)


async def run_migration(conn: "aiosqlite.Connection", migration: Migration) -> None:
    """Run a single migration.

    Args:
        conn: Database connection.
        migration: Migration to run.
    """
    await migration.up(conn)

"""
Initial database schema migration.

This migration creates the initial tables:
- sessions
- threads
- messages
- checkpoints
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from clia.persistence.migrations import register_migration

if TYPE_CHECKING:
    import aiosqlite

__all__: list[str] = []


@register_migration(version=1, name="initial_schema")
async def up(conn: "aiosqlite.Connection") -> None:
    """Create initial schema.

    Args:
        conn: Database connection.
    """
    # Sessions table
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            description TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            metadata TEXT DEFAULT '{}'
        )
    """)

    # Threads table
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS threads (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            title TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            message_count INTEGER DEFAULT 0,
            metadata TEXT DEFAULT '{}',
            FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
        )
    """)

    # Messages table
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY,
            thread_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            thinking TEXT,
            tool_calls TEXT DEFAULT '[]',
            tool_result TEXT,
            usage TEXT DEFAULT '{}',
            metadata TEXT DEFAULT '{}',
            FOREIGN KEY (thread_id) REFERENCES threads(id) ON DELETE CASCADE
        )
    """)

    # Checkpoints table
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS checkpoints (
            id TEXT PRIMARY KEY,
            thread_id TEXT NOT NULL,
            message_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            description TEXT DEFAULT '',
            state TEXT DEFAULT '{}',
            metadata TEXT DEFAULT '{}',
            FOREIGN KEY (thread_id) REFERENCES threads(id) ON DELETE CASCADE,
            FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
        )
    """)

    # Indexes
    await conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_threads_session_id ON threads(session_id)
    """)

    await conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_messages_thread_id ON messages(thread_id)
    """)

    await conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_messages_created_at ON messages(created_at)
    """)

    await conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_checkpoints_thread_id ON checkpoints(thread_id)
    """)

    await conn.commit()


async def down(conn: "aiosqlite.Connection") -> None:
    """Rollback initial schema.

    Args:
        conn: Database connection.
    """
    await conn.execute("DROP TABLE IF EXISTS checkpoints")
    await conn.execute("DROP TABLE IF EXISTS messages")
    await conn.execute("DROP TABLE IF EXISTS threads")
    await conn.execute("DROP TABLE IF EXISTS sessions")
    await conn.commit()

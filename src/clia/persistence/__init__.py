"""
Persistence layer for CLIA.

This module provides async SQLite-based persistence for:

- Sessions (named workspaces)
- Threads (conversations within sessions)
- Messages (individual messages with metadata)
- Checkpoints (conversation state snapshots)

The persistence layer uses the repository pattern for clean
separation between domain logic and data access.

Example:
    >>> store = ConversationStore(config)
    >>> await store.initialize()
    >>> session = await store.create_session("my-project")
    >>> thread = await store.create_thread(session.id)
    >>> await store.add_message(thread.id, "Hello!", role="user")
"""

from __future__ import annotations

__all__ = [
    "Database",
    "ConversationStore",
    "Session",
    "Thread",
    "Message",
    "Checkpoint",
]


def __getattr__(name: str) -> object:
    """Lazy import of persistence components."""
    if name == "Database":
        from clia.persistence.database import Database

        return Database
    if name == "ConversationStore":
        from clia.persistence.store import ConversationStore

        return ConversationStore
    if name in ("Session", "Thread", "Message", "Checkpoint"):
        from clia.persistence import models

        return getattr(models, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

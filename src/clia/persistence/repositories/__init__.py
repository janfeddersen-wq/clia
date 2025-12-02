"""
Repository pattern implementations for data access.

This module provides repository classes for each domain entity:

- SessionRepository: Session CRUD operations
- ThreadRepository: Thread CRUD operations
- MessageRepository: Message CRUD operations
- CheckpointRepository: Checkpoint CRUD operations

Repositories abstract database operations and provide a clean API
for the domain layer.
"""

from __future__ import annotations

__all__ = [
    "BaseRepository",
    "SessionRepository",
    "ThreadRepository",
    "MessageRepository",
    "CheckpointRepository",
]


def __getattr__(name: str) -> object:
    """Lazy import of repositories."""
    if name == "BaseRepository":
        from clia.persistence.repositories.base import BaseRepository

        return BaseRepository
    if name == "SessionRepository":
        from clia.persistence.repositories.sessions import SessionRepository

        return SessionRepository
    if name == "ThreadRepository":
        from clia.persistence.repositories.threads import ThreadRepository

        return ThreadRepository
    if name == "MessageRepository":
        from clia.persistence.repositories.messages import MessageRepository

        return MessageRepository
    if name == "CheckpointRepository":
        from clia.persistence.repositories.checkpoints import CheckpointRepository

        return CheckpointRepository
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

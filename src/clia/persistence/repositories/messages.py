"""
Message repository.

This module provides data access for Message entities.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import TYPE_CHECKING, Any

from clia.persistence.models import Message, MessageRole, ToolCall, ToolResult
from clia.persistence.repositories.base import BaseRepository

if TYPE_CHECKING:
    pass

__all__ = ["MessageRepository"]

logger = logging.getLogger(__name__)


class MessageRepository(BaseRepository[Message]):
    """Repository for Message entities.

    Provides CRUD operations for messages.

    Example:
        >>> repo = MessageRepository(db)
        >>> msg = await repo.create(thread_id="t-123", content="Hello", role="user")
        >>> messages = await repo.list_by_thread("t-123")
    """

    table_name = "messages"

    async def create(
        self,
        thread_id: str,
        content: str,
        role: str = "user",
        thinking: str | None = None,
        tool_calls: list[ToolCall] | None = None,
        tool_result: ToolResult | None = None,
        usage: dict[str, int] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Message:
        """Create a new message.

        Args:
            thread_id: Parent thread ID.
            content: Message content.
            role: Message role (user, assistant, system, tool).
            thinking: Optional thinking content.
            tool_calls: Optional tool calls.
            tool_result: Optional tool result.
            usage: Optional token usage.
            metadata: Optional metadata.

        Returns:
            Created message.
        """
        # Convert role string to enum
        role_enum = MessageRole[role.upper()]

        message = Message(
            thread_id=thread_id,
            role=role_enum,
            content=content,
            thinking=thinking,
            tool_calls=tuple(tool_calls or []),
            tool_result=tool_result,
            usage=usage or {},
            metadata=metadata or {},
        )

        # Serialize tool calls
        tool_calls_json = json.dumps(
            [{"id": tc.id, "name": tc.name, "arguments": tc.arguments} for tc in message.tool_calls]
        )

        # Serialize tool result
        tool_result_json = None
        if message.tool_result:
            tool_result_json = json.dumps({
                "tool_call_id": message.tool_result.tool_call_id,
                "content": message.tool_result.content,
                "success": message.tool_result.success,
                "error": message.tool_result.error,
            })

        async with self.db.transaction() as conn:
            await conn.execute(
                """
                INSERT INTO messages (
                    id, thread_id, role, content, created_at,
                    thinking, tool_calls, tool_result, usage, metadata
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message.id,
                    message.thread_id,
                    message.role.name,
                    message.content,
                    message.created_at.isoformat(),
                    message.thinking,
                    tool_calls_json,
                    tool_result_json,
                    json.dumps(message.usage),
                    json.dumps(message.metadata),
                ),
            )

        # Update thread message count
        from clia.persistence.repositories.threads import ThreadRepository

        thread_repo = ThreadRepository(self._db)
        await thread_repo.increment_message_count(thread_id)

        logger.debug(f"Created message: {message.id}")
        return message

    async def get(self, id: str) -> Message | None:
        """Get a message by ID.

        Args:
            id: Message ID.

        Returns:
            Message or None if not found.
        """
        row = await self.db.fetchone(
            "SELECT * FROM messages WHERE id = ?",
            (id,),
        )

        if row is None:
            return None

        return self._row_to_message(row)

    async def list_by_thread(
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
            List of messages ordered by created_at asc.
        """
        sql = "SELECT * FROM messages WHERE thread_id = ?"
        params: list[Any] = [thread_id]

        if before_id is not None:
            sql += " AND created_at < (SELECT created_at FROM messages WHERE id = ?)"
            params.append(before_id)

        sql += " ORDER BY created_at ASC"

        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit)

        rows = await self.db.fetchall(sql, tuple(params))
        return [self._row_to_message(row) for row in rows]

    async def delete(self, id: str) -> bool:
        """Delete a message.

        Args:
            id: Message ID.

        Returns:
            True if deleted, False if not found.
        """
        if not await self.exists(id):
            return False

        async with self.db.transaction() as conn:
            await conn.execute(
                "DELETE FROM messages WHERE id = ?",
                (id,),
            )

        logger.debug(f"Deleted message: {id}")
        return True

    async def delete_after(self, thread_id: str, message_id: str) -> int:
        """Delete all messages after a specific message.

        Args:
            thread_id: Thread ID.
            message_id: Message ID to delete after.

        Returns:
            Number of messages deleted.
        """
        async with self.db.transaction() as conn:
            cursor = await conn.execute(
                """
                DELETE FROM messages
                WHERE thread_id = ?
                AND created_at > (SELECT created_at FROM messages WHERE id = ?)
                """,
                (thread_id, message_id),
            )
            return cursor.rowcount

    def _row_to_message(self, row: Any) -> Message:
        """Convert a database row to a Message.

        Args:
            row: Database row.

        Returns:
            Message instance.
        """
        data = self._row_to_dict(row)

        # Parse role
        role = MessageRole[data["role"]]

        # Parse tool calls
        tool_calls_data = json.loads(data.get("tool_calls", "[]"))
        tool_calls = tuple(
            ToolCall(id=tc["id"], name=tc["name"], arguments=tc["arguments"])
            for tc in tool_calls_data
        )

        # Parse tool result
        tool_result = None
        if data.get("tool_result"):
            tr_data = json.loads(data["tool_result"])
            tool_result = ToolResult(
                tool_call_id=tr_data["tool_call_id"],
                content=tr_data["content"],
                success=tr_data.get("success", True),
                error=tr_data.get("error"),
            )

        return Message(
            id=data["id"],
            thread_id=data["thread_id"],
            role=role,
            content=data["content"],
            created_at=datetime.fromisoformat(data["created_at"]),
            thinking=data.get("thinking"),
            tool_calls=tool_calls,
            tool_result=tool_result,
            usage=json.loads(data.get("usage", "{}")),
            metadata=json.loads(data.get("metadata", "{}")),
        )

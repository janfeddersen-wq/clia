"""
Thinking content models.

This module defines data models for extended thinking content.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

__all__ = ["ThinkingContent", "ThinkingBlock", "ThinkingMetadata"]


@dataclass(frozen=True)
class ThinkingBlock:
    """A block of thinking content.

    Attributes:
        content: The thinking text.
        type: Type of thinking (reasoning, planning, reflection).
        timestamp: When this block was generated.
    """

    content: str
    type: str = "reasoning"
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ThinkingMetadata:
    """Metadata about thinking extraction.

    Attributes:
        source: Source of the thinking (model name).
        method: Extraction method used.
        tokens: Token count for thinking.
    """

    source: str = ""
    method: str = "native"  # native, regex, xml
    tokens: int = 0


@dataclass
class ThinkingContent:
    """Complete thinking content from a response.

    Attributes:
        blocks: List of thinking blocks.
        metadata: Extraction metadata.
        raw: Raw thinking text (if available).

    Example:
        >>> thinking = ThinkingContent(
        ...     blocks=[ThinkingBlock(content="Let me think...")],
        ...     raw="Let me think..."
        ... )
    """

    blocks: list[ThinkingBlock] = field(default_factory=list)
    metadata: ThinkingMetadata = field(default_factory=ThinkingMetadata)
    raw: str = ""

    @property
    def is_empty(self) -> bool:
        """Check if thinking is empty."""
        return len(self.blocks) == 0 and not self.raw

    @property
    def text(self) -> str:
        """Get combined thinking text."""
        if self.raw:
            return self.raw
        return "\n\n".join(block.content for block in self.blocks)

    @property
    def summary(self) -> str:
        """Get a short summary of thinking."""
        text = self.text
        if len(text) <= 100:
            return text
        return text[:97] + "..."

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization.

        Returns:
            Dictionary representation.
        """
        return {
            "blocks": [
                {
                    "content": b.content,
                    "type": b.type,
                    "timestamp": b.timestamp.isoformat(),
                }
                for b in self.blocks
            ],
            "metadata": {
                "source": self.metadata.source,
                "method": self.metadata.method,
                "tokens": self.metadata.tokens,
            },
            "raw": self.raw,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ThinkingContent:
        """Create from dictionary.

        Args:
            data: Dictionary data.

        Returns:
            ThinkingContent instance.
        """
        blocks = [
            ThinkingBlock(
                content=b["content"],
                type=b.get("type", "reasoning"),
                timestamp=datetime.fromisoformat(b["timestamp"]),
            )
            for b in data.get("blocks", [])
        ]

        metadata_data = data.get("metadata", {})
        metadata = ThinkingMetadata(
            source=metadata_data.get("source", ""),
            method=metadata_data.get("method", "native"),
            tokens=metadata_data.get("tokens", 0),
        )

        return cls(
            blocks=blocks,
            metadata=metadata,
            raw=data.get("raw", ""),
        )

    @classmethod
    def from_raw(cls, text: str, source: str = "") -> ThinkingContent:
        """Create from raw text.

        Args:
            text: Raw thinking text.
            source: Source identifier.

        Returns:
            ThinkingContent instance.
        """
        return cls(
            blocks=[ThinkingBlock(content=text)] if text else [],
            metadata=ThinkingMetadata(source=source, method="raw"),
            raw=text,
        )

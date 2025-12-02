"""
Thinking content extractor.

This module provides utilities for extracting thinking content
from model responses.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from clia.thinking.models import ThinkingBlock, ThinkingContent, ThinkingMetadata

if TYPE_CHECKING:
    pass

__all__ = ["ThinkingExtractor"]


class ThinkingExtractor:
    """Extracts thinking content from model responses.

    Supports multiple extraction methods:
    - Native: Uses model's native thinking output
    - XML: Extracts from <thinking> tags
    - Regex: Uses pattern matching

    Example:
        >>> extractor = ThinkingExtractor()
        >>> thinking = extractor.extract(response)
        >>> print(thinking.text)
    """

    # Patterns for XML-style thinking
    XML_PATTERNS = [
        re.compile(r"<thinking>(.*?)</thinking>", re.DOTALL),
        re.compile(r"<thought>(.*?)</thought>", re.DOTALL),
        re.compile(r"<reasoning>(.*?)</reasoning>", re.DOTALL),
    ]

    # Patterns for markdown-style thinking
    MARKDOWN_PATTERNS = [
        re.compile(r"```thinking\n(.*?)```", re.DOTALL),
        re.compile(r"\*\*Thinking:\*\*\s*(.*?)(?=\n\n|$)", re.DOTALL),
    ]

    def __init__(self, prefer_native: bool = True) -> None:
        """Initialize the extractor.

        Args:
            prefer_native: Prefer native thinking over extraction.
        """
        self._prefer_native = prefer_native

    def extract(
        self,
        response: Any,
        source: str = "",
    ) -> ThinkingContent:
        """Extract thinking from a response.

        Args:
            response: Response object or string.
            source: Source identifier.

        Returns:
            ThinkingContent with extracted thinking.
        """
        # Handle different response types
        if hasattr(response, "thinking") and response.thinking:
            # Native thinking from provider
            return self._from_native(response.thinking, source)

        if hasattr(response, "content"):
            content = response.content
        elif isinstance(response, str):
            content = response
        else:
            return ThinkingContent()

        # Try XML extraction
        thinking = self._extract_xml(content, source)
        if not thinking.is_empty:
            return thinking

        # Try markdown extraction
        thinking = self._extract_markdown(content, source)
        if not thinking.is_empty:
            return thinking

        return ThinkingContent()

    def _from_native(
        self,
        thinking: str,
        source: str,
    ) -> ThinkingContent:
        """Create ThinkingContent from native thinking.

        Args:
            thinking: Native thinking string.
            source: Source identifier.

        Returns:
            ThinkingContent.
        """
        return ThinkingContent(
            blocks=[ThinkingBlock(content=thinking, type="reasoning")],
            metadata=ThinkingMetadata(
                source=source,
                method="native",
                tokens=len(thinking.split()),
            ),
            raw=thinking,
        )

    def _extract_xml(
        self,
        content: str,
        source: str,
    ) -> ThinkingContent:
        """Extract thinking from XML tags.

        Args:
            content: Content to search.
            source: Source identifier.

        Returns:
            ThinkingContent.
        """
        blocks: list[ThinkingBlock] = []

        for pattern in self.XML_PATTERNS:
            matches = pattern.findall(content)
            for match in matches:
                blocks.append(ThinkingBlock(
                    content=match.strip(),
                    type="reasoning",
                ))

        if blocks:
            raw = "\n\n".join(b.content for b in blocks)
            return ThinkingContent(
                blocks=blocks,
                metadata=ThinkingMetadata(
                    source=source,
                    method="xml",
                    tokens=len(raw.split()),
                ),
                raw=raw,
            )

        return ThinkingContent()

    def _extract_markdown(
        self,
        content: str,
        source: str,
    ) -> ThinkingContent:
        """Extract thinking from markdown formatting.

        Args:
            content: Content to search.
            source: Source identifier.

        Returns:
            ThinkingContent.
        """
        blocks: list[ThinkingBlock] = []

        for pattern in self.MARKDOWN_PATTERNS:
            matches = pattern.findall(content)
            for match in matches:
                blocks.append(ThinkingBlock(
                    content=match.strip(),
                    type="reasoning",
                ))

        if blocks:
            raw = "\n\n".join(b.content for b in blocks)
            return ThinkingContent(
                blocks=blocks,
                metadata=ThinkingMetadata(
                    source=source,
                    method="markdown",
                    tokens=len(raw.split()),
                ),
                raw=raw,
            )

        return ThinkingContent()

    def remove_thinking(
        self,
        content: str,
    ) -> str:
        """Remove thinking sections from content.

        Args:
            content: Content with thinking sections.

        Returns:
            Content with thinking removed.
        """
        result = content

        for pattern in self.XML_PATTERNS:
            result = pattern.sub("", result)

        for pattern in self.MARKDOWN_PATTERNS:
            result = pattern.sub("", result)

        # Clean up extra whitespace
        result = re.sub(r"\n{3,}", "\n\n", result)
        return result.strip()

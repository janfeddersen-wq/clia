"""
Thinking content formatter.

This module provides utilities for formatting thinking content
for display and storage.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from clia.thinking.models import ThinkingContent

__all__ = ["ThinkingFormatter"]

DisplayMode = Literal["hidden", "collapsed", "expanded"]


class ThinkingFormatter:
    """Formats thinking content for display.

    Supports multiple display modes:
    - hidden: Don't display thinking
    - collapsed: Show summary with expand option
    - expanded: Show full thinking

    Example:
        >>> formatted = ThinkingFormatter.format(thinking, mode="collapsed")
        >>> print(formatted)
    """

    # ANSI color codes
    THINKING_COLOR = "\033[90m"  # Gray
    RESET = "\033[0m"

    # Unicode symbols
    COLLAPSED_SYMBOL = "▶"  # Right-pointing triangle
    EXPANDED_SYMBOL = "▼"  # Down-pointing triangle
    THINKING_SYMBOL = "💭"  # Thought bubble

    @classmethod
    def format(
        cls,
        thinking: ThinkingContent,
        mode: DisplayMode = "collapsed",
        use_colors: bool = True,
        max_collapsed_length: int = 100,
    ) -> str:
        """Format thinking for display.

        Args:
            thinking: ThinkingContent to format.
            mode: Display mode.
            use_colors: Whether to use ANSI colors.
            max_collapsed_length: Max length for collapsed mode.

        Returns:
            Formatted string.
        """
        if thinking.is_empty or mode == "hidden":
            return ""

        color = cls.THINKING_COLOR if use_colors else ""
        reset = cls.RESET if use_colors else ""

        if mode == "collapsed":
            return cls._format_collapsed(
                thinking,
                color,
                reset,
                max_collapsed_length,
            )
        else:  # expanded
            return cls._format_expanded(thinking, color, reset)

    @classmethod
    def _format_collapsed(
        cls,
        thinking: ThinkingContent,
        color: str,
        reset: str,
        max_length: int,
    ) -> str:
        """Format in collapsed mode.

        Args:
            thinking: ThinkingContent.
            color: Color escape code.
            reset: Reset escape code.
            max_length: Max summary length.

        Returns:
            Formatted string.
        """
        summary = thinking.summary
        if len(summary) > max_length:
            summary = summary[:max_length - 3] + "..."

        return (
            f"{color}{cls.COLLAPSED_SYMBOL} "
            f"{cls.THINKING_SYMBOL} Thinking: {summary}{reset}"
        )

    @classmethod
    def _format_expanded(
        cls,
        thinking: ThinkingContent,
        color: str,
        reset: str,
    ) -> str:
        """Format in expanded mode.

        Args:
            thinking: ThinkingContent.
            color: Color escape code.
            reset: Reset escape code.

        Returns:
            Formatted string.
        """
        lines = [
            f"{color}{cls.EXPANDED_SYMBOL} {cls.THINKING_SYMBOL} Thinking:{reset}",
        ]

        # Format content with indentation
        text = thinking.text
        for line in text.split("\n"):
            lines.append(f"{color}  {line}{reset}")

        return "\n".join(lines)

    @classmethod
    def format_for_storage(cls, thinking: ThinkingContent) -> str:
        """Format thinking for database storage.

        Args:
            thinking: ThinkingContent.

        Returns:
            Plain text for storage.
        """
        return thinking.text

    @classmethod
    def format_for_markdown(cls, thinking: ThinkingContent) -> str:
        """Format thinking as markdown.

        Args:
            thinking: ThinkingContent.

        Returns:
            Markdown-formatted string.
        """
        if thinking.is_empty:
            return ""

        lines = [
            "<details>",
            "<summary>💭 Thinking</summary>",
            "",
            thinking.text,
            "",
            "</details>",
        ]

        return "\n".join(lines)

    @classmethod
    def format_for_json(cls, thinking: ThinkingContent) -> dict:
        """Format thinking for JSON serialization.

        Args:
            thinking: ThinkingContent.

        Returns:
            Dictionary for JSON.
        """
        return thinking.to_dict()

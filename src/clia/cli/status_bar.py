"""
Status bar for the CLI interface.

This module provides a status bar that displays agent, context usage,
and model information below the input area.
"""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from prompt_toolkit.formatted_text import FormattedText

__all__ = ["StatusBar"]


class StatusBar:
    """Manages the status bar display below the input area.

    Tracks and displays:
    - Current agent name
    - Context/token usage (used/max with percentage)
    - Current model name

    Example:
        >>> status = StatusBar()
        >>> status.update(agent="main", tokens_used=2000, model="claude-3-5-sonnet")
        >>> toolbar_text = status.get_toolbar()
    """

    DEFAULT_MAX_CONTEXT = 200000

    def __init__(self, no_color: bool = False) -> None:
        """Initialize the status bar.

        Args:
            no_color: Disable colors in output.
        """
        self._no_color = no_color
        self._agent: str = "main"
        self._tokens_used: int = 0
        self._max_context: int = self.DEFAULT_MAX_CONTEXT
        self._model: str = ""

    def update(
        self,
        agent: str | None = None,
        tokens_used: int | None = None,
        max_context: int | None = None,
        model: str | None = None,
    ) -> None:
        """Update status bar values.

        Args:
            agent: Current agent name.
            tokens_used: Total tokens used in context.
            max_context: Maximum context size.
            model: Current model name.
        """
        if agent is not None:
            self._agent = agent
        if tokens_used is not None:
            self._tokens_used = tokens_used
        if max_context is not None:
            self._max_context = max_context
        if model is not None:
            self._model = model

    def add_tokens(self, prompt_tokens: int = 0, completion_tokens: int = 0) -> None:
        """Add tokens to the usage counter.

        Args:
            prompt_tokens: Number of prompt tokens to add.
            completion_tokens: Number of completion tokens to add.
        """
        self._tokens_used += prompt_tokens + completion_tokens

    def reset_tokens(self) -> None:
        """Reset token counter to zero."""
        self._tokens_used = 0

    def get_divider(self, width: int | None = None) -> str:
        """Get a horizontal divider line.

        Args:
            width: Width of divider. Defaults to terminal width.

        Returns:
            Horizontal line string.
        """
        if width is None:
            width = shutil.get_terminal_size().columns
        return "\u2500" * width

    def get_toolbar(self) -> list[tuple[str, str]]:
        """Get the formatted toolbar text for prompt-toolkit.

        Returns:
            List of (style, text) tuples for prompt-toolkit.
        """
        width = shutil.get_terminal_size().columns
        divider = self.get_divider(width)

        percentage = (
            (self._tokens_used / self._max_context * 100)
            if self._max_context > 0
            else 0
        )
        context_str = f"{self._tokens_used:,}/{self._max_context:,} ({percentage:.1f}%)"

        model_display = self._model if self._model else "unknown"
        if len(model_display) > 30:
            model_display = model_display[:27] + "..."

        status_parts = [
            f"agent: {self._agent}",
            f"ctx: {context_str}",
            f"model: {model_display}",
        ]
        status_line = " | ".join(status_parts)

        if self._no_color:
            return [("", status_line)]

        return [
            ("class:status-label", "agent: "),
            ("class:status-value", self._agent),
            ("class:status-separator", " | "),
            ("class:status-label", "ctx: "),
            ("class:status-value", context_str),
            ("class:status-separator", " | "),
            ("class:status-label", "model: "),
            ("class:status-value", model_display),
        ]

    def get_toolbar_callable(self) -> Any:
        """Get a callable that returns the toolbar text.

        This is used for dynamic updates in prompt-toolkit.

        Returns:
            Callable that returns toolbar formatted text.
        """
        return lambda: self.get_toolbar()

    @property
    def agent(self) -> str:
        """Get current agent name."""
        return self._agent

    @property
    def tokens_used(self) -> int:
        """Get current token usage."""
        return self._tokens_used

    @property
    def max_context(self) -> int:
        """Get maximum context size."""
        return self._max_context

    @property
    def model(self) -> str:
        """Get current model name."""
        return self._model

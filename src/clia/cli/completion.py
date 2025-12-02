"""
Auto-completion system.

This module provides auto-completion for the CLI.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterable

from prompt_toolkit.completion import Completer, Completion

if TYPE_CHECKING:
    from prompt_toolkit.document import Document

__all__ = ["CliaCompleter"]


class CliaCompleter(Completer):
    """Auto-completer for CLIA.

    Provides completions for commands, file paths, and more.

    Example:
        >>> completer = CliaCompleter()
        >>> completions = completer.get_completions(document, event)
    """

    COMMANDS = [
        ("/help", "Show available commands"),
        ("/exit", "Exit CLIA"),
        ("/quit", "Exit CLIA"),
        ("/clear", "Clear the screen"),
        ("/history", "Show input history"),
        ("/session", "Manage sessions"),
        ("/session new", "Create new session"),
        ("/session list", "List all sessions"),
        ("/session switch", "Switch to session"),
        ("/thread", "Start a new thread"),
        ("/checkpoint", "Manage checkpoints"),
        ("/checkpoint create", "Create checkpoint"),
        ("/checkpoint list", "List checkpoints"),
        ("/checkpoint restore", "Restore checkpoint"),
        ("/yolo", "Toggle YOLO mode"),
        ("/config", "Show configuration"),
        ("/tools", "List available tools"),
    ]

    def __init__(self) -> None:
        """Initialize the completer."""
        pass

    def get_completions(
        self,
        document: Document,
        complete_event: object,
    ) -> Iterable[Completion]:
        """Get completions for the current input.

        Args:
            document: Current document.
            complete_event: Completion event.

        Yields:
            Completion objects.
        """
        text = document.text_before_cursor

        if text.startswith("/"):
            for cmd, desc in self.COMMANDS:
                if cmd.startswith(text):
                    yield Completion(
                        cmd,
                        start_position=-len(text),
                        display=cmd,
                        display_meta=desc,
                    )
            return

        if "/" in text or "~" in text or text.startswith("."):
            yield from self._get_file_completions(text)

    def _get_file_completions(
        self,
        text: str,
    ) -> Iterable[Completion]:
        """Get file path completions.

        Args:
            text: Current text.

        Yields:
            Completion objects.
        """
        from pathlib import Path

        words = text.split()
        if not words:
            return

        last_word = words[-1]

        try:
            path = Path(last_word).expanduser()

            if path.is_dir():
                parent = path
                prefix = ""
            else:
                parent = path.parent
                prefix = path.name

            if parent.exists():
                for item in sorted(parent.iterdir()):
                    if item.name.startswith(prefix) and not item.name.startswith("."):
                        display = item.name
                        if item.is_dir():
                            display += "/"

                        yield Completion(
                            str(item),
                            start_position=-len(last_word),
                            display=display,
                            display_meta="dir" if item.is_dir() else "file",
                        )
        except Exception:
            pass

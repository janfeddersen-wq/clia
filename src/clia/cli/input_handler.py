"""
Input processing and key bindings.

This module handles user input processing with prompt-toolkit.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from clia.config.models import CliConfig
    from clia.cli.status_bar import StatusBar
    from prompt_toolkit import PromptSession
    from prompt_toolkit.history import FileHistory

__all__ = ["InputHandler"]


class InputHandler:
    """Handles user input processing.

    Uses a persistent PromptSession with file-backed history.

    Example:
        >>> handler = InputHandler(config)
        >>> user_input = await handler.get_input()
    """

    def __init__(
        self,
        config: CliConfig,
        no_color: bool = False,
        status_bar: StatusBar | None = None,
    ) -> None:
        """Initialize the input handler.

        Args:
            config: CLI configuration.
            no_color: Disable colors.
            status_bar: Status bar for displaying agent/context info.
        """
        self._config = config
        self._no_color = no_color
        self._status_bar = status_bar
        self._session: PromptSession[str] | None = None

    def _get_session(self) -> PromptSession[str]:
        """Get or create the prompt session.

        Returns:
            The PromptSession instance.
        """
        if self._session is None:
            from prompt_toolkit import PromptSession
            from prompt_toolkit.history import FileHistory
            from prompt_toolkit.styles import Style
            from clia.cli.completion import CliaCompleter

            history_path = self._config.history_file.expanduser()
            history_path.parent.mkdir(parents=True, exist_ok=True)

            style_dict = {
                "prompt": "ansigreen bold",
                "bottom-toolbar": "bg:default noreverse nounderline",
                "bottom-toolbar.text": "bg:default noreverse",
                "divider": "ansibrightblack bg:default noreverse",
                "status-label": "ansibrightblack bg:default noreverse",
                "status-value": "ansicyan bg:default noreverse",
                "status-separator": "ansibrightblack bg:default noreverse",
            }
            style = None if self._no_color else Style.from_dict(style_dict)

            bottom_toolbar = None
            if self._status_bar is not None:
                bottom_toolbar = self._status_bar.get_toolbar_callable()

            self._session = PromptSession(
                message=[("class:prompt", "❯ ")],
                history=FileHistory(str(history_path)),
                style=style,
                multiline=False,
                enable_history_search=True,
                completer=CliaCompleter(),
                complete_while_typing=False,
                bottom_toolbar=bottom_toolbar,
            )

        return self._session

    async def get_input(self) -> str | None:
        """Get user input.

        Returns:
            User input string or None on EOF/interrupt.
        """
        try:
            session = self._get_session()
            result = await session.prompt_async()
            return result.strip() if result else None
        except EOFError:
            return None
        except KeyboardInterrupt:
            return None

    def add_to_history(self, text: str) -> None:
        """Add text to history.

        Args:
            text: Text to add.
        """
        if text:
            session = self._get_session()
            session.history.append_string(text)

    def clear_history(self) -> None:
        """Clear input history.

        Note: This only affects the in-memory history. File history persists.
        """
        if self._session is not None:
            self._session.history = self._get_session().history.__class__(
                str(self._config.history_file.expanduser())
            )

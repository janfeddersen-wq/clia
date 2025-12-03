"""
Terminal UI with fixed input area.

This module provides a prompt-toolkit Application with a fixed layout:
- Scrollable output area at top
- Fixed input area with dividers at bottom
- Status bar below input
"""

from __future__ import annotations

import asyncio
import shutil
from typing import TYPE_CHECKING, Callable

from prompt_toolkit import Application
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.document import Document
from prompt_toolkit.filters import Condition
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import (
    ConditionalContainer,
    FormattedTextControl,
    HSplit,
    Layout,
    Window,
    WindowAlign,
)
from prompt_toolkit.layout.controls import BufferControl
from prompt_toolkit.layout.processors import BeforeInput
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import TextArea

if TYPE_CHECKING:
    from clia.cli.status_bar import StatusBar

__all__ = ["TerminalUI"]


class TerminalUI:
    """Terminal UI with fixed input area at bottom.

    Provides:
    - Scrollable output area
    - Fixed input with horizontal dividers
    - Status bar showing agent/context/model

    Example:
        >>> ui = TerminalUI(status_bar)
        >>> async for user_input in ui.run():
        ...     ui.append_output(f"You said: {user_input}")
    """

    def __init__(
        self,
        status_bar: StatusBar,
        no_color: bool = False,
    ) -> None:
        """Initialize the terminal UI.

        Args:
            status_bar: Status bar instance.
            no_color: Disable colors.
        """
        self._status_bar = status_bar
        self._no_color = no_color
        self._output_lines: list[tuple[str, str]] = []
        self._input_ready = asyncio.Event()
        self._current_input: str | None = None
        self._should_exit = False
        self._app: Application | None = None

        self._input_buffer = Buffer(
            name="input",
            multiline=False,
            accept_handler=self._on_accept,
        )

        self._output_buffer = Buffer(
            name="output",
            read_only=True,
        )

    def _get_divider(self) -> str:
        """Get horizontal divider line."""
        width = shutil.get_terminal_size().columns
        return "\u2500" * width

    def _get_top_divider(self) -> FormattedText:
        """Get formatted top divider."""
        return FormattedText([("class:divider", self._get_divider())])

    def _get_bottom_divider(self) -> FormattedText:
        """Get formatted bottom divider."""
        return FormattedText([("class:divider", self._get_divider())])

    def _get_status_text(self) -> FormattedText:
        """Get formatted status bar text."""
        return FormattedText(self._status_bar.get_toolbar())

    def _on_accept(self, buff: Buffer) -> bool:
        """Handle input acceptance."""
        self._current_input = buff.text
        self._input_ready.set()
        return False

    def _create_layout(self) -> Layout:
        """Create the prompt-toolkit layout."""
        from prompt_toolkit.layout.dimension import Dimension

        output_window = Window(
            content=BufferControl(buffer=self._output_buffer),
            wrap_lines=True,
            height=Dimension(weight=1),
        )

        top_divider = Window(
            content=FormattedTextControl(self._get_top_divider),
            height=1,
        )

        input_window = Window(
            content=BufferControl(
                buffer=self._input_buffer,
                input_processors=[BeforeInput([("class:prompt", "\u276f ")])],
            ),
            height=Dimension(min=1, max=10),
            wrap_lines=True,
        )

        bottom_divider = Window(
            content=FormattedTextControl(self._get_bottom_divider),
            height=1,
        )

        status_window = Window(
            content=FormattedTextControl(self._get_status_text),
            height=1,
        )

        return Layout(
            HSplit([
                output_window,
                top_divider,
                input_window,
                bottom_divider,
                status_window,
            ]),
            focused_element=input_window,
        )

    def _create_keybindings(self) -> KeyBindings:
        """Create key bindings."""
        kb = KeyBindings()

        @kb.add("c-c")
        def handle_ctrl_c(event) -> None:
            """Handle Ctrl+C."""
            self._input_buffer.reset()

        @kb.add("c-d")
        def handle_ctrl_d(event) -> None:
            """Handle Ctrl+D (exit)."""
            self._should_exit = True
            self._current_input = None
            self._input_ready.set()

        @kb.add("enter")
        def handle_enter(event) -> None:
            """Handle Enter key."""
            self._input_buffer.validate_and_handle()

        return kb

    def _create_style(self) -> Style | None:
        """Create the style."""
        if self._no_color:
            return None

        return Style.from_dict({
            "prompt": "ansigreen bold",
            "divider": "ansibrightblack",
            "status-label": "ansibrightblack",
            "status-value": "ansicyan",
            "status-separator": "ansibrightblack",
            "output": "",
            "output.thinking": "ansibrightblack italic",
            "output.response": "ansigreen",
            "output.error": "ansired bold",
            "output.warning": "ansiyellow",
            "output.info": "ansiblue",
            "output.success": "ansigreen",
        })

    def _create_application(self) -> Application:
        """Create the prompt-toolkit application."""
        return Application(
            layout=self._create_layout(),
            key_bindings=self._create_keybindings(),
            style=self._create_style(),
            full_screen=True,
            mouse_support=False,
        )

    def append_output(self, text: str, style: str = "") -> None:
        """Append text to output area.

        Args:
            text: Text to append.
            style: Optional style class.
        """
        current = self._output_buffer.text
        if current:
            new_text = current + "\n" + text
        else:
            new_text = text
        self._output_buffer.set_document(
            Document(text=new_text, cursor_position=len(new_text)),
            bypass_readonly=True,
        )
        if self._app:
            self._app.invalidate()

    def clear_output(self) -> None:
        """Clear the output area."""
        self._output_buffer.set_document(
            Document(text="", cursor_position=0),
            bypass_readonly=True,
        )
        if self._app:
            self._app.invalidate()

    def clear_input(self) -> None:
        """Clear the input buffer."""
        self._input_buffer.reset()

    async def get_input(self) -> str | None:
        """Wait for and return user input.

        Returns:
            User input string or None on exit.
        """
        self._input_ready.clear()
        self._current_input = None
        self.clear_input()

        await self._input_ready.wait()

        if self._should_exit:
            return None

        return self._current_input

    async def run(self) -> None:
        """Run the UI application."""
        self._app = self._create_application()
        await self._app.run_async()

    def exit(self) -> None:
        """Exit the application."""
        self._should_exit = True
        if self._app:
            self._app.exit()
